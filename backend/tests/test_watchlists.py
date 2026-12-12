import base64
import json
import tempfile
from pathlib import Path
from unittest import IsolatedAsyncioTestCase

import httpx
from pydantic import ValidationError

from api.schemas.watchlists import (
    WatchlistCreateRequest,
    WatchlistTargetCreateRequest,
    WatchlistTargetUpdateRequest,
)
from api.watchlists import get_watchlist_service
from config import Settings
from main import create_app
from storage import AlertRepository
from storage.watchlist_repository import WatchlistRepository
from tests.test_alerts import request
from tests.test_mint_inspection import (
    AUTHORITY_BYTES,
    base_mint,
    rpc_response,
)
from watchlists.errors import (
    DuplicateWatchlistEntry,
    WatchlistValidationError,
)
from watchlists.service import WatchlistService
from watchtower.watchlist_scanner import TargetScanResult, WatchlistScanner

WALLET = "11111111111111111111111111111111"
PROGRAM = "TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA"
MINT = "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v"


def wallet_rpc_handler(request_value: httpx.Request) -> httpx.Response:
    body = json.loads(request_value.content)
    method = body["method"]
    if method == "getBalance":
        result = {"context": {"slot": 11}, "value": 123_456_789}
    elif method == "getAccountInfo":
        result = {
            "context": {"slot": 12},
            "value": {
                "data": ["", "base64"],
                "executable": False,
                "lamports": 123_456_789,
                "owner": WALLET,
                "rentEpoch": 0,
                "space": 0,
            },
        }
    elif method == "getTokenAccountsByOwner":
        program_id = body["params"][1]["programId"]
        result = {
            "context": {"slot": 13},
            "value": [
                {
                    "pubkey": "TokenAccount111111111111111111111111111111",
                    "account": {
                        "data": {
                            "program": "spl-token",
                            "parsed": {
                                "type": "account",
                                "info": {
                                    "mint": MINT,
                                    "owner": WALLET,
                                    "state": "initialized",
                                    "tokenAmount": {
                                        "amount": "1000000",
                                        "decimals": 6,
                                        "uiAmount": 1.0,
                                        "uiAmountString": "1.0",
                                    },
                                },
                            },
                            "space": 165,
                        },
                        "executable": False,
                        "lamports": 2_039_280,
                        "owner": "TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA",
                    },
                }
            ]
            if program_id
            == "TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA"
            else [],
        }
    elif method == "getSignaturesForAddress":
        result = [
            {
                "signature": "Signature11111111111111111111111111111111111",
                "slot": 14,
                "err": None,
                "memo": None,
                "blockTime": 1_700_000_000,
                "confirmationStatus": "confirmed",
            }
        ]
    else:
        raise AssertionError(f"Unexpected RPC method: {method}")
    return httpx.Response(
        200,
        json={"jsonrpc": "2.0", "id": 1, "result": result},
    )


def program_rpc_handler(request_value: httpx.Request) -> httpx.Response:
    body = json.loads(request_value.content)
    method = body["method"]
    if method == "getAccountInfo":
        result = {
            "context": {"slot": 21},
            "value": {
                "data": [
                    base64.b64encode(b"\x01" * 100).decode("ascii"),
                    "base64",
                ],
                "executable": True,
                "lamports": 5_000_000,
                "owner": "BPFLoaderUpgradeab1e11111111111111111111111",
                "rentEpoch": 0,
                "space": 100,
            },
        }
    elif method == "getSignaturesForAddress":
        result = []
    else:
        raise AssertionError(f"Unexpected RPC method: {method}")
    return httpx.Response(
        200,
        json={"jsonrpc": "2.0", "id": 1, "result": result},
    )


def mint_rpc_handler(request_value: httpx.Request) -> httpx.Response:
    body = json.loads(request_value.content)
    method = body["method"]
    if method == "getAccountInfo":
        return httpx.Response(
            200,
            json=rpc_response(
                base_mint(
                    mint_authority=AUTHORITY_BYTES,
                    freeze_authority=None,
                    supply=1_000_000,
                    decimals=6,
                )
            ),
        )
    if method == "getTokenLargestAccounts":
        return httpx.Response(
            200,
            json={
                "jsonrpc": "2.0",
                "id": 1,
                "result": {"context": {"slot": 31}, "value": []},
            },
        )
    raise AssertionError(f"Unexpected RPC method: {method}")


class WatchlistTestCase(IsolatedAsyncioTestCase):
    def setUp(self) -> None:
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.database_path = (
            Path(self.temporary_directory.name) / "watchlists.db"
        )
        self.settings = Settings(
            _env_file=None,
            solana_network="mainnet-beta",
            solana_rpc_url=(
                "https://rpc-user:rpc-secret@solana-mainnet.g.alchemy.com/"
                "v2/credential-path"
            ),
            solana_rpc_timeout_seconds=1,
            solana_rpc_max_attempts=1,
            solana_rpc_retry_base_seconds=0.1,
            solana_rpc_retry_max_seconds=0.5,
            database_path=self.database_path,
        )
        self.alert_repository = AlertRepository(self.database_path)
        self.repository = WatchlistRepository(
            self.alert_repository.database
        )

    def tearDown(self) -> None:
        self.temporary_directory.cleanup()

    def service(self, scanner: WatchlistScanner) -> WatchlistService:
        return WatchlistService(
            self.settings,
            self.repository,
            self.alert_repository,
            scanner=scanner,
        )

    def create_watchlist(self) -> str:
        return self.repository.create_watchlist(
            "Demo monitoring",
            "Test targets",
        ).id

    def add_target(
        self,
        watchlist_id: str,
        *,
        address: str,
        target_type: str,
        network: str = "mainnet-beta",
    ):
        return self.service(
            WatchlistScanner(self.settings)
        ).add_target(
            watchlist_id,
            WatchlistTargetCreateRequest(
                address=address,
                target_type=target_type,
                network=network,
                label=f"Demo {target_type}",
            ),
        )


class WatchlistCrudTests(WatchlistTestCase):
    async def test_duplicate_watchlist_name_is_rejected(self) -> None:
        self.create_watchlist()
        service = self.service(WatchlistScanner(self.settings))
        with self.assertRaises(DuplicateWatchlistEntry):
            service.create_watchlist(
                WatchlistCreateRequest(name="Demo monitoring")
            )

    async def test_watchlist_and_target_crud_persist(self) -> None:
        watchlist_id = self.create_watchlist()
        target = self.add_target(
            watchlist_id,
            address=WALLET,
            target_type="wallet",
        )

        restarted = WatchlistRepository(self.alert_repository.database)
        detail = restarted.get_watchlist(watchlist_id)

        self.assertEqual(detail.name, "Demo monitoring")
        self.assertEqual(detail.target_count, 1)
        self.assertEqual(detail.targets[0].id, target.id)
        self.assertTrue(detail.targets[0].active)

    async def test_duplicate_target_is_rejected(self) -> None:
        watchlist_id = self.create_watchlist()
        self.add_target(
            watchlist_id,
            address=WALLET,
            target_type="wallet",
        )
        with self.assertRaises(DuplicateWatchlistEntry):
            self.add_target(
                watchlist_id,
                address=WALLET,
                target_type="wallet",
            )

    async def test_invalid_address_and_network_are_rejected(self) -> None:
        watchlist_id = self.create_watchlist()
        service = self.service(
            WatchlistScanner(self.settings)
        )
        with self.assertRaises(WatchlistValidationError):
            service.add_target(
                watchlist_id,
                WatchlistTargetCreateRequest(
                    address="0" * 32,
                    target_type="wallet",
                    network="mainnet-beta",
                ),
            )
        with self.assertRaises(WatchlistValidationError):
            service.add_target(
                watchlist_id,
                WatchlistTargetCreateRequest.model_construct(
                    address=WALLET,
                    target_type="wallet",
                    network="devnet",
                    label=None,
                    description=None,
                ),
            )
        with self.assertRaises(ValidationError):
            WatchlistTargetCreateRequest(
                address=WALLET,
                target_type="wallet",
                network="devnet",
            )

    async def test_invalid_target_type_is_rejected_by_schema(self) -> None:
        with self.assertRaises(ValidationError):
            WatchlistTargetCreateRequest(
                address=WALLET,
                target_type="contract",
                network="mainnet-beta",
            )

    async def test_target_update_and_filtering(self) -> None:
        watchlist_id = self.create_watchlist()
        target = self.add_target(
            watchlist_id,
            address=WALLET,
            target_type="wallet",
        )
        updated = self.repository.update_target(
            watchlist_id,
            target.id,
            WatchlistTargetUpdateRequest(active=False, label="Paused"),
        )
        paused = self.repository.get_watchlist(
            watchlist_id,
            active=False,
        )
        active = self.repository.get_watchlist(
            watchlist_id,
            active=True,
        )

        self.assertFalse(updated.active)
        self.assertEqual(len(paused.targets), 1)
        self.assertEqual(active.targets, [])

    async def test_deleted_target_keeps_scan_history(self) -> None:
        watchlist_id = self.create_watchlist()
        target = self.add_target(
            watchlist_id,
            address=WALLET,
            target_type="wallet",
        )
        self.repository.record_scan(
            target.id,
            observed_state={"balance_lamports": 1},
            evidence_provenance={"source": "test"},
            scan_status="complete",
            evidence_completeness="complete",
            warnings=[],
        )

        self.repository.delete_target(watchlist_id, target.id)
        scans = self.repository.list_scans(
            target.id,
            limit=50,
            offset=0,
        )

        self.assertIsNone(self.repository.get_target(target.id))
        self.assertEqual(scans.total, 1)


class WatchlistScannerTests(WatchlistTestCase):
    async def test_state_change_creates_event_snapshot(self) -> None:
        balance_calls = 0

        def changing_handler(request_value: httpx.Request) -> httpx.Response:
            nonlocal balance_calls
            body = json.loads(request_value.content)
            if body["method"] == "getBalance":
                balance_calls += 1
                return httpx.Response(
                    200,
                    json={
                        "jsonrpc": "2.0",
                        "id": 1,
                        "result": {
                            "context": {"slot": balance_calls},
                            "value": balance_calls * 100,
                        },
                    },
                )
            return wallet_rpc_handler(request_value)

        watchlist_id = self.create_watchlist()
        target = self.add_target(
            watchlist_id,
            address=WALLET,
            target_type="wallet",
        )
        async with httpx.AsyncClient(
            transport=httpx.MockTransport(changing_handler)
        ) as client:
            service = self.service(WatchlistScanner(self.settings, client=client))
            first = await service.scan_target(target.id)
            second = await service.scan_target(target.id)

        self.assertEqual(first.events[0].event_type, "initial_observation")
        self.assertEqual(second.events[0].event_type, "state_changed")
        self.assertNotEqual(
            first.snapshot.snapshot_hash,
            second.snapshot.snapshot_hash,
        )

    async def test_wallet_scan_records_initial_observation_once(self) -> None:
        watchlist_id = self.create_watchlist()
        target = self.add_target(
            watchlist_id,
            address=WALLET,
            target_type="wallet",
        )
        async with httpx.AsyncClient(
            transport=httpx.MockTransport(wallet_rpc_handler)
        ) as client:
            service = self.service(WatchlistScanner(self.settings, client=client))
            first = await service.scan_target(target.id)
            second = await service.scan_target(target.id)

        self.assertEqual(first.snapshot.scan_status, "complete")
        self.assertEqual(first.snapshot.evidence_completeness, "complete")
        self.assertEqual(len(first.events), 1)
        self.assertEqual(first.events[0].event_type, "initial_observation")
        self.assertEqual(second.events, [])
        self.assertEqual(
            first.snapshot.observed_state["balance_lamports"],
            123_456_789,
        )
        self.assertEqual(
            first.snapshot.observed_state["token_account_count"],
            1,
        )
        serialized_snapshot = first.snapshot.model_dump_json()
        self.assertNotIn("rpc-secret", serialized_snapshot)
        self.assertNotIn("credential-path", serialized_snapshot)
        self.assertNotIn("rpc-user", serialized_snapshot)

    async def test_program_scan_does_not_interpret_bytecode(self) -> None:
        watchlist_id = self.create_watchlist()
        target = self.add_target(
            watchlist_id,
            address=PROGRAM,
            target_type="program",
        )
        async with httpx.AsyncClient(
            transport=httpx.MockTransport(program_rpc_handler)
        ) as client:
            result = await self.service(
                WatchlistScanner(self.settings, client=client)
            ).scan_target(target.id)

        state = result.snapshot.observed_state
        self.assertTrue(state["executable"])
        self.assertFalse(state["upgrade_authority_interpreted"])
        self.assertFalse(state["bytecode_semantics_interpreted"])
        self.assertEqual(state["data_length"], 100)
        self.assertEqual(result.snapshot.scan_status, "partial")

    async def test_mint_scan_persists_detection_alert_without_duplicates(
        self,
    ) -> None:
        account_info_calls = 0

        def counted_handler(request_value: httpx.Request) -> httpx.Response:
            nonlocal account_info_calls
            body = json.loads(request_value.content)
            if body["method"] == "getAccountInfo":
                account_info_calls += 1
            return mint_rpc_handler(request_value)

        watchlist_id = self.create_watchlist()
        target = self.add_target(
            watchlist_id,
            address=MINT,
            target_type="mint",
        )
        async with httpx.AsyncClient(
            transport=httpx.MockTransport(counted_handler)
        ) as client:
            service = self.service(WatchlistScanner(self.settings, client=client))
            first = await service.scan_target(target.id)
            second = await service.scan_target(target.id)
            history = service.list_scans(target.id, limit=50, offset=0)

        alerts, total = self.alert_repository.list_alerts()
        self.assertEqual(total, 1)
        self.assertEqual(alerts[0].rule_id, "ACTIVE_MINT_AUTHORITY")
        self.assertEqual(first.snapshot.observed_state["target_kind"], "mint")
        mint_state = first.snapshot.observed_state["mint"]
        self.assertEqual(
            mint_state["supply_semantics"],
            "standard-mint-supply",
        )
        self.assertIn("Supply is the raw confirmed", mint_state["supply_note"])
        self.assertEqual(account_info_calls, 2)
        self.assertEqual(second.events, [])
        self.assertIsNotNone(first.snapshot.detection_evaluation_id)
        self.assertIsNotNone(second.snapshot.detection_evaluation_id)
        self.assertNotEqual(
            first.snapshot.detection_evaluation_id,
            second.snapshot.detection_evaluation_id,
        )
        self.assertEqual(first.snapshot.network, "mainnet-beta")
        self.assertIn(
            "detection_evaluation_id",
            first.snapshot.evidence_provenance,
        )
        self.assertEqual(len(first.snapshot.associated_alerts), 1)
        self.assertEqual(
            first.snapshot.associated_alerts[0].rule_id,
            "ACTIVE_MINT_AUTHORITY",
        )
        self.assertEqual(
            first.snapshot.associated_alerts[0].rule_version,
            "1.1.0",
        )
        self.assertEqual(
            first.snapshot.associated_alerts[0].current_status,
            "NEW",
        )
        self.assertEqual(history.total, 2)
        self.assertEqual(history.items[0].network, "mainnet-beta")
        self.assertNotEqual(
            history.items[0].detection_evaluation_id,
            history.items[1].detection_evaluation_id,
        )
        self.assertEqual(
            history.items[1].snapshot_hash,
            first.snapshot.snapshot_hash,
        )
        self.assertEqual(
            history.items[1].observed_state,
            first.snapshot.observed_state,
        )
        self.assertTrue(
            all(len(item.associated_alerts) == 1 for item in history.items)
        )
        alerts_after_history, total_after_history = (
            self.alert_repository.list_alerts()
        )
        self.assertEqual(total_after_history, 1)
        self.assertEqual(len(alerts_after_history), 1)

    async def test_mint_scan_without_alert_has_empty_alert_linkage(
        self,
    ) -> None:
        def no_alert_handler(request_value: httpx.Request) -> httpx.Response:
            body = json.loads(request_value.content)
            if body["method"] == "getAccountInfo":
                return httpx.Response(
                    200,
                    json=rpc_response(
                        base_mint(
                            mint_authority=None,
                            freeze_authority=None,
                            supply=1_000_000,
                            decimals=6,
                        )
                    ),
                )
            if body["method"] == "getTokenLargestAccounts":
                return httpx.Response(
                    200,
                    json={
                        "jsonrpc": "2.0",
                        "id": 1,
                        "result": {
                            "context": {"slot": 31},
                            "value": [],
                        },
                    },
                )
            raise AssertionError(f"Unexpected RPC method: {body['method']}")

        watchlist_id = self.create_watchlist()
        target = self.add_target(
            watchlist_id,
            address=MINT,
            target_type="mint",
        )
        async with httpx.AsyncClient(
            transport=httpx.MockTransport(no_alert_handler)
        ) as client:
            result = await self.service(
                WatchlistScanner(self.settings, client=client)
            ).scan_target(target.id)

        self.assertEqual(result.snapshot.associated_alerts, [])
        self.assertIsNotNone(result.snapshot.detection_evaluation_id)
        correlation = self.alert_repository.get_evaluation_alerts(
            result.snapshot.detection_evaluation_id
        )
        self.assertIsNotNone(correlation)
        self.assertEqual(correlation.alert_count, 0)
        self.assertEqual(self.alert_repository.list_alerts()[1], 0)

    async def test_legacy_snapshot_without_evaluation_link_is_compatible(
        self,
    ) -> None:
        watchlist_id = self.create_watchlist()
        target = self.add_target(
            watchlist_id,
            address=MINT,
            target_type="mint",
        )
        self.repository.record_scan(
            target.id,
            observed_state={
                "target_kind": "mint",
                "mint": {
                    "decimals": 6,
                    "supply_raw": "1",
                },
            },
            evidence_provenance={
                "source": "legacy-test",
                "network": "devnet",
            },
            scan_status="complete",
            evidence_completeness="partial",
            warnings=["legacy evidence lacks newer fields"],
        )
        history = self.repository.list_scans(
            target.id,
            limit=50,
            offset=0,
        )

        self.assertEqual(history.items[0].associated_alerts, [])
        self.assertIsNone(history.items[0].detection_evaluation_id)
        self.assertEqual(history.items[0].network, "devnet")
        self.assertNotIn(
            "supply_semantics",
            history.items[0].observed_state["mint"],
        )

    async def test_rpc_failure_is_persisted_as_failed_evidence(self) -> None:
        watchlist_id = self.create_watchlist()
        target = self.add_target(
            watchlist_id,
            address=WALLET,
            target_type="wallet",
        )

        def handler(request_value: httpx.Request) -> httpx.Response:
            return httpx.Response(429, headers={"Retry-After": "1"})

        async with httpx.AsyncClient(
            transport=httpx.MockTransport(handler)
        ) as client:
            result = await self.service(
                WatchlistScanner(self.settings, client=client)
            ).scan_target(target.id)

        self.assertEqual(result.snapshot.scan_status, "failed")
        self.assertEqual(
            result.snapshot.evidence_completeness,
            "unavailable",
        )
        self.assertEqual(
            result.snapshot.observed_state["account_status"],
            "unavailable",
        )
        self.assertEqual(
            result.snapshot.observed_state["intent_or_reputation"],
            "not_assessed",
        )
        self.assertTrue(result.snapshot.warnings)

    async def test_rpc_timeout_is_partial_or_failed_not_safe(self) -> None:
        watchlist_id = self.create_watchlist()
        target = self.add_target(
            watchlist_id,
            address=WALLET,
            target_type="wallet",
        )

        def handler(request_value: httpx.Request) -> httpx.Response:
            raise httpx.ReadTimeout("timed out", request=request_value)

        async with httpx.AsyncClient(
            transport=httpx.MockTransport(handler)
        ) as client:
            result = await self.service(
                WatchlistScanner(self.settings, client=client)
            ).scan_target(target.id)

        self.assertEqual(result.snapshot.scan_status, "failed")
        self.assertEqual(
            result.snapshot.observed_state["intent_or_reputation"],
            "not_assessed",
        )


class WatchlistApiTests(WatchlistTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.application = create_app(
            self.settings,
            alert_repository=self.alert_repository,
        )

    async def test_api_crud_and_validation(self) -> None:
        created = await request(
            self.application,
            "POST",
            "/api/v1/watchlists",
            json={"name": "API list", "description": "Test"},
        )
        watchlist_id = created.json()["id"]
        target = await request(
            self.application,
            "POST",
            f"/api/v1/watchlists/{watchlist_id}/targets",
            json={
                "address": WALLET,
                "target_type": "wallet",
                "network": "mainnet-beta",
                "label": "Wallet",
            },
        )
        invalid = await request(
            self.application,
            "GET",
            f"/api/v1/watchlists/{watchlist_id}"
            "?target_type=program",
        )

        self.assertEqual(created.status_code, 201)
        self.assertEqual(target.status_code, 201)
        self.assertEqual(invalid.status_code, 200)
        self.assertEqual(invalid.json()["targets"], [])
        self.assertIn(
            "/api/v1/watchlists/targets/{target_id}/scan",
            self.application.openapi()["paths"],
        )

    async def test_api_missing_records_are_safe(self) -> None:
        missing = "0" * 32
        response = await request(
            self.application,
            "GET",
            f"/api/v1/watchlists/{missing}",
        )
        self.assertEqual(response.status_code, 404)

    async def test_api_scan_uses_service_override(self) -> None:
        class CompleteScanner:
            async def scan(self, target) -> TargetScanResult:
                return TargetScanResult(
                    observed_state={
                        "target_kind": target.target_type,
                        "account_status": "exists",
                        "intent_or_reputation": "not_assessed",
                    },
                    evidence_provenance={
                        "source": "test",
                        "network": "mainnet-beta",
                    },
                    scan_status="complete",
                    evidence_completeness="complete",
                    warnings=[],
                )

        watchlist = self.repository.create_watchlist("Scan", None)
        target = self.repository.add_target(
            watchlist.id,
            WatchlistTargetCreateRequest(
                address=WALLET,
                target_type="wallet",
                network="mainnet-beta",
            ),
        )
        self.application.dependency_overrides[get_watchlist_service] = (
            lambda: self.service(
                CompleteScanner()
            )
        )

        response = await request(
            self.application,
            "POST",
            f"/api/v1/watchlists/targets/{target.id}/scan",
            json={},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["snapshot"]["scan_status"], "complete")

    async def test_correlated_alert_can_start_explicit_sentinel_investigation(
        self,
    ) -> None:
        from api.sentinel import get_investigation_service
        from sentinel.investigation import InvestigationService
        from storage.investigation_repository import InvestigationRepository
        from tests.test_sentinel import StubProvider, valid_draft

        watchlist_id = self.create_watchlist()
        target = self.add_target(
            watchlist_id,
            address=MINT,
            target_type="mint",
        )
        async with httpx.AsyncClient(
            transport=httpx.MockTransport(mint_rpc_handler)
        ) as client:
            scanned = await self.service(
                WatchlistScanner(self.settings, client=client)
            ).scan_target(target.id)

        self.assertEqual(len(scanned.snapshot.associated_alerts), 1)
        alert_id = scanned.snapshot.associated_alerts[0].alert_id
        provider = StubProvider(
            valid_draft(evidence_id="EV-ALERT-CURRENT")
        )
        investigation_repository = InvestigationRepository(
            self.alert_repository.database
        )
        self.application.dependency_overrides[get_investigation_service] = (
            lambda: InvestigationService(
                self.settings,
                self.alert_repository,
                investigation_repository,
                provider=provider,
            )
        )

        response = await request(
            self.application,
            "POST",
            "/api/v1/sentinel/investigate",
            json={"alert_id": alert_id},
        )

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json()["source_type"], "alert")
        self.assertEqual(response.json()["source_id"], alert_id)
        self.assertEqual(provider.calls, 1)
