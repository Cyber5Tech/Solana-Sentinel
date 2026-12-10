import asyncio
import json
import tempfile
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path
from unittest import IsolatedAsyncioTestCase
from unittest.mock import patch

import httpx

from api.schemas.due_diligence import DueDiligenceRequest
from api.schemas.holder_analysis import (
    AggregatedOwner,
    HolderAnalysisResponse,
    HolderAnalysisSource,
    HolderCoverage,
    HolderSourceSlots,
    LargestTokenAccount,
)
from api.schemas.mint_inspection import (
    AuthorityState,
    InspectedAccount,
    MintExtensionInfo,
    MintInspectionResponse,
    MintInspectionSource,
)
from api.schemas.threat_intelligence import (
    IntelligenceCoverage,
    IntelligenceProviderAttribution,
    IntelligenceSubject,
    ProviderIntelligenceResult,
    ThreatIntelligenceLookupResponse,
)
from api.schemas.watchtower import (
    PoolTransactionCounts,
    TokenIdentity,
    TokenLiquidity,
    TokenMarketData,
    TokenScanResponse,
    TokenScanSource,
    TokenTradingActivity,
    TopPoolSummary,
    UnavailableField,
)
from api.sentinel import get_due_diligence_service
from config import Settings
from main import create_app
from sentinel.due_diligence import DueDiligenceService
from sentinel.errors import (
    DueDiligenceNetworkMismatchError,
    DueDiligenceTimeoutError,
    InvalidAIResponseError,
    InvalidEvidenceReferenceError,
)
from sentinel.evidence import build_due_diligence_packet
from storage import AlertRepository
from storage.database import SCHEMA_VERSION
from storage.due_diligence_repository import DueDiligenceRepository
from storage.intelligence_repository import IntelligenceRepository
from tests.test_alerts import request
from watchtower.errors import SolanaRpcTimeoutError
from watchtower.mint_inspector import SPL_TOKEN_PROGRAM_ID, TOKEN_2022_PROGRAM_ID

MINT = "4rXmMRPR8ywSENLydegCPGKVsBDj7ytETqVSweQats42"
AUTHORITY = "9xQeWvG816bUx9EPfK8fJ8n7yYxJm4YJH4nF8Q7Q7Q7Q"
TOKEN_ACCOUNT = "4zMMC9srt5Ri5X14GAgXhaHii3GnPAEERYPJgZJDncDU"
POOL = "FDrY5i5kuadZ1ik8gPS26qjj9Rw9mpufXMegGC2HNSP7"


def mint_evidence(
    *,
    network: str = "mainnet-beta",
    program: str = "spl-token",
    mint_authority: str | None = AUTHORITY,
    include_extension: bool = True,
) -> MintInspectionResponse:
    return MintInspectionResponse(
        account=InspectedAccount(
            address=MINT,
            owner_program_id=(
                TOKEN_2022_PROGRAM_ID
                if program == "token-2022"
                else SPL_TOKEN_PROGRAM_ID
            ),
            token_program=program,
            lamports=1_000_000,
            space=82,
            executable=False,
            slot=100,
        ),
        mint_authority=AuthorityState(
            status="present" if mint_authority else "revoked",
            address=mint_authority,
        ),
        freeze_authority=AuthorityState(status="revoked"),
        decimals=6,
        is_initialized=True,
        supply_raw="1000000000",
        supply_ui="1000",
        is_native_mint=False,
        supply_semantics="standard-mint-supply",
        supply_note="Supply is the raw confirmed mint supply adjusted by decimals.",
        extensions=(
            [
                MintExtensionInfo(
                    type_id=14,
                    name="TransferHook",
                    data_length=64,
                    decoded=True,
                    details={
                        "authority": AUTHORITY,
                        "program_id": AUTHORITY,
                    },
                )
            ]
            if program == "token-2022" and include_extension
            else []
        ),
        source=MintInspectionSource(
            network=network,
            rpc_host="solana-mainnet.g.alchemy.com",
        ),
        inspected_at=datetime.now(timezone.utc),
    )


def holder_evidence(
    *,
    network: str = "mainnet-beta",
    owner_share: Decimal = Decimal("40"),
) -> HolderAnalysisResponse:
    percentage = owner_share
    return HolderAnalysisResponse(
        mint_address=MINT,
        token_program="spl-token",
        supply_raw="1000000000",
        supply_ui="1000",
        supply_decimals=6,
        supply_status="available",
        supply_note="Percentages use the confirmed mint-account supply.",
        largest_accounts=[
            LargestTokenAccount(
                address=TOKEN_ACCOUNT,
                owner_address=AUTHORITY,
                owner_resolved=True,
                balance_raw="400000000",
                balance_ui="400",
                percentage_of_verified_supply=percentage,
            )
        ],
        owners=[
            AggregatedOwner(
                owner_address=AUTHORITY,
                owner_resolved=True,
                token_account_count=1,
                token_account_addresses=[TOKEN_ACCOUNT],
                balance_raw="400000000",
                balance_ui="400",
                percentage_of_verified_supply=percentage,
            )
        ],
        coverage=HolderCoverage(
            mode="partial_largest_token_accounts",
            token_accounts_returned=1,
            token_accounts_resolved=1,
            token_accounts_unresolved=0,
            unique_owners_resolved=1,
            coverage_note=(
                "This result contains only the RPC-provided largest token "
                "accounts."
            ),
            comprehensive_requirements=(
                "Comprehensive concentration requires complete token-account "
                "enumeration."
            ),
        ),
        warnings=[],
        source=HolderAnalysisSource(
            methods=[
                "getAccountInfo",
                "getTokenLargestAccounts",
                "getMultipleAccounts",
            ],
            network=network,
            rpc_host="solana-mainnet.g.alchemy.com",
        ),
        source_slots=HolderSourceSlots(
            mint_account=100,
            largest_accounts=200,
            owner_resolution=201,
        ),
        slot=200,
        observed_at=datetime.now(timezone.utc),
    )


def market_evidence(
    *,
    fetched_at: datetime | None = None,
    include_pool: bool = True,
    partial: bool = False,
) -> TokenScanResponse:
    fetched = fetched_at or datetime.now(timezone.utc)
    unavailable = (
        [
            UnavailableField(
                field="market.market_cap_usd",
                reason=(
                    "CoinGecko did not provide a verified market cap."
                ),
            )
        ]
        if partial
        else []
    )
    return TokenScanResponse(
        mint_address=MINT,
        token=TokenIdentity(
            address=MINT,
            name="Sentinel Demo",
            symbol="SENT",
            decimals=6,
            coingecko_coin_id="sentinel-demo",
        ),
        market=TokenMarketData(
            price_usd=None if partial else Decimal("0.25"),
            fdv_usd=Decimal("250000"),
            market_cap_usd=None if partial else Decimal("200000"),
            total_supply=Decimal("1000000000"),
            normalized_total_supply=Decimal("1000"),
        ),
        liquidity=TokenLiquidity(total_reserve_usd=Decimal("75000")),
        trading_activity=TokenTradingActivity(
            volume_24h_usd=Decimal("12500"),
            last_trade_at=fetched - timedelta(minutes=2),
        ),
        top_pools=(
            [
                TopPoolSummary(
                    address=POOL,
                    name="SENT / SOL",
                    dex_id="raydium",
                    requested_token_side="base",
                    base_token_id=f"solana_{MINT}",
                    quote_token_id=(
                        "solana_So11111111111111111111111111111111111111112"
                    ),
                    reserve_in_usd=Decimal("75000"),
                    volume_24h_usd=Decimal("12500"),
                    price_change_24h_percentage=Decimal("-5.2"),
                    transactions_24h=PoolTransactionCounts(
                        buys=40,
                        sells=30,
                        buyers=25,
                        sellers=20,
                        unique_traders=45,
                    ),
                    created_at=fetched - timedelta(days=5),
                    last_trade_at=fetched - timedelta(minutes=2),
                )
            ]
            if include_pool
            else []
        ),
        unavailable_fields=unavailable,
        availability_note="Null fields were not supplied by CoinGecko.",
        source=TokenScanSource(
            endpoint=f"/onchain/networks/solana/tokens/{MINT}",
        ),
        fetched_at=fetched,
    )


def valid_draft(evidence_id: str = "EV-TOKEN-IDENTITY") -> dict:
    return {
        "investigation_summary": (
            "The supplied market, on-chain and Watchtower evidence was reviewed."
        ),
        "summary_evidence_ids": [evidence_id],
        "market_overview": [
            {
                "claim": "CoinGecko supplied the cited market observation.",
                "evidence_ids": [evidence_id],
            }
        ],
        "liquidity_and_trading": [
            {
                "claim": "Liquidity and trading require contextual review.",
                "evidence_ids": [evidence_id],
            }
        ],
        "onchain_observations": [
            {
                "claim": "The mint evidence is an on-chain observation.",
                "evidence_ids": [evidence_id],
            }
        ],
        "holder_concentration": [
            {
                "claim": "Holder evidence remains a partial account sample.",
                "evidence_ids": [evidence_id],
            }
        ],
        "watchtower_findings": [
            {
                "claim": "Watchtower outcomes are deterministic evidence.",
                "evidence_ids": [evidence_id],
            }
        ],
        "third_party_observations": [
            {
                "claim": "Third-party evidence remains conditional.",
                "evidence_ids": [evidence_id],
            }
        ],
        "cross_source_analysis": [
            {
                "claim": "Sources must be reviewed without an automatic verdict.",
                "evidence_ids": [evidence_id],
            }
        ],
        "risk_considerations": [
            {
                "claim": "Review authority and partial coverage in context.",
                "evidence_ids": [evidence_id],
            }
        ],
        "evidence_gaps": [
            {
                "description": "Evidence coverage is limited.",
                "evidence_ids": [evidence_id],
            }
        ],
        "recommended_follow_up": [
            {
                "action": "Re-run the assessment after evidence changes.",
                "rationale": "This run is only a point-in-time observation.",
                "evidence_ids": [evidence_id],
            }
        ],
        "confidence_assessment": {
            "level": "low",
            "rationale": "Confidence is bounded by source coverage.",
            "evidence_ids": [evidence_id],
        },
        "limitations": [
            "AI interpretation does not create a security verdict."
        ],
    }


class StubProvider:
    name = "deepseek"
    model = "deepseek-flash"

    def __init__(self, payload: dict | str | None = None) -> None:
        self.payload = payload or valid_draft()
        self.calls = 0
        self.system_prompt = ""
        self.evidence_json = ""

    async def generate_json(self, *, system_prompt: str, evidence_json: str) -> str:
        self.calls += 1
        self.system_prompt = system_prompt
        self.evidence_json = evidence_json
        return (
            self.payload
            if isinstance(self.payload, str)
            else json.dumps(self.payload)
        )


class SlowProvider(StubProvider):
    async def generate_json(self, *, system_prompt: str, evidence_json: str) -> str:
        await asyncio.sleep(1)
        return await super().generate_json(
            system_prompt=system_prompt,
            evidence_json=evidence_json,
        )


class StubInspector:
    def __init__(self, result=None, error=None) -> None:
        self.result = result
        self.error = error
        self.calls = 0

    async def inspect(self, mint_address: str):
        self.calls += 1
        if self.error:
            raise self.error
        return self.result


class StubHolderAnalyzer:
    def __init__(self, result=None) -> None:
        self.result = result
        self.calls = 0

    async def analyze(self, mint_address: str, *, mint_evidence=None):
        self.calls += 1
        return self.result


class StubMarketScanner:
    def __init__(self, result=None, error=None) -> None:
        self.result = result
        self.error = error
        self.calls = 0

    async def scan(self, mint_address: str):
        self.calls += 1
        if self.error:
            raise self.error
        return self.result


class DueDiligenceTests(IsolatedAsyncioTestCase):
    def setUp(self) -> None:
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.database_path = (
            Path(self.temporary_directory.name) / "due-diligence.db"
        )
        self.settings = Settings(
            _env_file=None,
            database_path=self.database_path,
            solana_network="mainnet-beta",
            solana_rpc_url=(
                "https://solana-mainnet.g.alchemy.com/v2/never-store-this"
            ),
            deepseek_api_key=None,
            coingecko_api_key="never-store-this-either",
        )
        self.alert_repository = AlertRepository(self.database_path)
        self.intelligence_repository = IntelligenceRepository(
            self.alert_repository.database
        )
        self.report_repository = DueDiligenceRepository(
            self.alert_repository.database
        )

    def tearDown(self) -> None:
        self.temporary_directory.cleanup()

    def service(
        self,
        *,
        provider=None,
        mint=None,
        holders=None,
        market=None,
        inspector_error=None,
    ) -> DueDiligenceService:
        return DueDiligenceService(
            self.settings,
            self.alert_repository,
            self.intelligence_repository,
            self.report_repository,
            provider=provider or StubProvider(),
            mint_inspector=StubInspector(
                result=mint or mint_evidence(),
                error=inspector_error,
            ),
            holder_analyzer=StubHolderAnalyzer(
                result=holders or holder_evidence()
            ),
            market_scanner=StubMarketScanner(
                result=market or market_evidence()
            ),
        )

    def seed_historical_observation(
        self,
        *,
        provider_id: str,
        provider_name: str,
        status: str,
    ) -> datetime:
        retrieved_at = datetime.now(timezone.utc)
        provider = IntelligenceProviderAttribution(
            provider_id=provider_id,
            provider_name=provider_name,
            attribution_url="https://provider.example/",
            documentation_url="https://provider.example/docs",
        )
        provider_result = ProviderIntelligenceResult(
            provider=provider,
            status=status,
            retrieved_at=retrieved_at,
            provider_observed_at=None,
            freshness="unknown",
            response_hash="a" * 64,
            provider_code="legacy",
            provider_message="Historical offline observation.",
            findings=[],
            coverage=IntelligenceCoverage(
                checked_fields=["authority"],
                unavailable_fields=[],
                limitations=["Historical provider observation."],
            ),
            warnings=[],
        )
        response = ThreatIntelligenceLookupResponse(
            lookup_id="b" * 32,
            requested_at=retrieved_at,
            completed_at=retrieved_at,
            subject=IntelligenceSubject(
                subject_type="mint",
                address=MINT,
                network="mainnet-beta",
            ),
            status=status,
            providers=[provider_result],
        )
        self.intelligence_repository.record_success(
            response.lookup_id,
            response,
        )
        return retrieved_at

    async def test_due_diligence_uses_stored_historical_observation(self) -> None:
        retrieved_at = self.seed_historical_observation(
            provider_id="goplus",
            provider_name="GoPlus Security",
            status="complete",
        )
        draft = valid_draft()
        draft["third_party_observations"] = [
            {
                "claim": "A historical third-party observation was available.",
                "evidence_ids": ["EV-EXTERNAL-INTELLIGENCE"],
            }
        ]
        service = DueDiligenceService(
            self.settings,
            self.alert_repository,
            self.intelligence_repository,
            self.report_repository,
            provider=StubProvider(draft),
            mint_inspector=StubInspector(result=mint_evidence()),
            holder_analyzer=StubHolderAnalyzer(result=holder_evidence()),
            market_scanner=StubMarketScanner(result=market_evidence()),
        )

        with patch(
            "httpx.AsyncClient.send",
            side_effect=AssertionError("no live provider request is allowed"),
        ):
            report = await service.investigate(
                DueDiligenceRequest(
                    mint_address=MINT,
                    network="mainnet-beta",
                )
            )

        third_party_source = next(
            source
            for source in report.collection.sources
            if source.source == "third_party_intelligence"
        )
        self.assertEqual(third_party_source.status, "available")
        self.assertEqual(third_party_source.observed_at, retrieved_at)
        evidence = next(
            item
            for item in report.evidence_items
            if item.evidence_id == "EV-EXTERNAL-INTELLIGENCE"
        )
        self.assertEqual(evidence.source, "GoPlus Security")
        self.assertEqual(evidence.data["provider_id"], "goplus")
        self.assertFalse(evidence.data["live_lookup_performed"])
        self.assertTrue(evidence.data["historical_only"])

    async def test_due_diligence_preserves_partial_stored_status(self) -> None:
        self.seed_historical_observation(
            provider_id="legacy-provider",
            provider_name="Legacy Provider",
            status="partial",
        )
        report = await self.service().investigate(
            DueDiligenceRequest(mint_address=MINT, network="mainnet-beta")
        )
        source = next(
            item
            for item in report.collection.sources
            if item.source == "third_party_intelligence"
        )
        evidence = next(
            item
            for item in report.evidence_items
            if item.evidence_id == "EV-EXTERNAL-INTELLIGENCE"
        )
        self.assertEqual(source.status, "partial")
        self.assertEqual(evidence.data["status"], "partial")
        self.assertFalse(evidence.data["live_lookup_performed"])

    async def test_due_diligence_preserves_unavailable_stored_status(self) -> None:
        self.seed_historical_observation(
            provider_id="legacy-provider",
            provider_name="Legacy Provider",
            status="unavailable",
        )
        report = await self.service().investigate(
            DueDiligenceRequest(mint_address=MINT, network="mainnet-beta")
        )
        source = next(
            item
            for item in report.collection.sources
            if item.source == "third_party_intelligence"
        )
        evidence = next(
            item
            for item in report.evidence_items
            if item.evidence_id == "EV-EXTERNAL-INTELLIGENCE"
        )
        self.assertEqual(source.status, "unavailable")
        self.assertEqual(evidence.data["status"], "unavailable")
        self.assertFalse(evidence.data["live_lookup_performed"])

    async def test_malformed_stored_observation_is_unavailable(self) -> None:
        observed_at = datetime.now(timezone.utc)
        timestamp = observed_at.isoformat().replace("+00:00", "Z")
        with self.intelligence_repository.database.transaction() as connection:
            connection.execute(
                """
                INSERT INTO intelligence_lookups (
                    id, subject_type, subject_address, network, status,
                    requested_at, completed_at, error_code,
                    error_status_code, created_at
                ) VALUES (?, 'mint', ?, 'mainnet-beta', 'complete',
                          ?, ?, NULL, NULL, ?)
                """,
                ("f" * 32, MINT, timestamp, timestamp, timestamp),
            )
            connection.execute(
                """
                INSERT INTO intelligence_provider_observations (
                    lookup_id, provider_id, provider_name, provider_status,
                    retrieved_at, provider_observed_at, freshness,
                    response_hash, provider_code, provider_message,
                    findings_count, response_json
                ) VALUES (?, 'legacy', 'Legacy Provider', 'complete',
                          ?, NULL, 'unknown', ?, 'legacy', NULL, 0, ?)
                """,
                ("f" * 32, timestamp, "a" * 64, "{malformed-json"),
            )

        report = await self.service().investigate(
            DueDiligenceRequest(mint_address=MINT, network="mainnet-beta")
        )
        source = next(
            item
            for item in report.collection.sources
            if item.source == "third_party_intelligence"
        )
        evidence = next(
            item
            for item in report.evidence_items
            if item.evidence_id == "EV-EXTERNAL-INTELLIGENCE"
        )

        self.assertEqual(source.status, "unavailable")
        self.assertEqual(evidence.data["status"], "unavailable")
        self.assertFalse(evidence.data["live_lookup_performed"])
        self.assertTrue(
            any(
                "could not be read safely" in warning
                for warning in evidence.data["limitations"]
            )
        )

    async def test_due_diligence_marks_absent_history_not_evaluated(self) -> None:
        report = await self.service().investigate(
            DueDiligenceRequest(mint_address=MINT, network="mainnet-beta")
        )
        source = next(
            item
            for item in report.collection.sources
            if item.source == "third_party_intelligence"
        )
        evidence = next(
            item
            for item in report.evidence_items
            if item.evidence_id == "EV-EXTERNAL-INTELLIGENCE"
        )
        self.assertEqual(source.status, "not_evaluated")
        self.assertEqual(evidence.data["status"], "not_evaluated")
        self.assertFalse(evidence.data["live_lookup_performed"])

    async def test_successful_workflow_uses_all_existing_services(self) -> None:
        provider = StubProvider()
        service = self.service(provider=provider)

        report = await service.investigate(
            DueDiligenceRequest(mint_address=MINT, network="mainnet-beta")
        )

        self.assertEqual(report.status, "completed")
        self.assertEqual(report.verdict, "no_automatic_verdict")
        self.assertEqual(report.collection.status, "partial")
        self.assertFalse(report.collection.is_comprehensive)
        self.assertEqual(report.identity.symbol, "SENT")
        self.assertEqual(provider.calls, 1)
        self.assertTrue(report.correlated_alerts)
        self.assertIn(
            "EV-COINGECKO-TOKEN",
            {item.evidence_id for item in report.evidence_items},
        )
        self.assertIn(
            "EV-HOLDERS-COVERAGE",
            {item.evidence_id for item in report.evidence_items},
        )
        self.assertIsNotNone(
            self.alert_repository.get_evaluation(report.evaluation_id)
        )
        self.assertEqual(
            self.report_repository.get(report.due_diligence_id),
            report,
        )
        for secret in (
            "never-store-this",
            "never-store-this-either",
        ):
            self.assertNotIn(secret, report.model_dump_json())
            self.assertNotIn(secret, provider.evidence_json)

    async def test_prompt_and_packet_distinguish_collection_boundaries(
        self,
    ) -> None:
        provider = StubProvider()

        await self.service(provider=provider).investigate(
            DueDiligenceRequest(mint_address=MINT, network="mainnet-beta")
        )

        normalized_prompt = " ".join(provider.system_prompt.split())
        self.assertIn(
            "The AI provider receives only the supplied evidence packet",
            normalized_prompt,
        )
        self.assertIn(
            "External market observations present in the packet were "
            "collected by the backend",
            normalized_prompt,
        )
        packet = json.loads(provider.evidence_json)
        self.assertIn(
            "collected by the backend",
            packet["collection_boundary_notice"],
        )
        self.assertIn(
            "coingecko_token",
            {item["category"] for item in packet["evidence_items"]},
        )

    async def test_false_no_external_data_claim_is_rejected(self) -> None:
        draft = valid_draft()
        draft["limitations"] = ["No external data was fetched."]

        with self.assertRaisesRegex(
            InvalidAIResponseError,
            "incorrectly claimed",
        ):
            await self.service(provider=StubProvider(draft)).investigate(
                DueDiligenceRequest(
                    mint_address=MINT,
                    network="mainnet-beta",
                )
            )

        self.assertEqual(self.report_repository.list().total, 0)

    async def test_no_external_data_claim_is_allowed_when_accurate(
        self,
    ) -> None:
        settings = Settings(
            _env_file=None,
            database_path=self.database_path,
            solana_network="devnet",
            solana_rpc_url="https://api.devnet.solana.com",
            deepseek_api_key=None,
        )
        alert_repository = AlertRepository(self.database_path)
        service = DueDiligenceService(
            settings,
            alert_repository,
            IntelligenceRepository(alert_repository.database),
            DueDiligenceRepository(alert_repository.database),
            provider=StubProvider(
                {
                    **valid_draft(),
                    "limitations": [
                        "No external data was fetched for this Devnet run."
                    ],
                }
            ),
            mint_inspector=StubInspector(
                result=mint_evidence(network="devnet")
            ),
            holder_analyzer=StubHolderAnalyzer(
                result=holder_evidence(network="devnet")
            ),
            market_scanner=StubMarketScanner(result=market_evidence()),
        )

        report = await service.investigate(
            DueDiligenceRequest(mint_address=MINT, network="devnet")
        )

        self.assertEqual(report.network, "devnet")
        self.assertEqual(service.market_scanner.calls, 0)
        packet = json.loads(service.provider.evidence_json)
        self.assertIn(
            "No backend-collected external market observations are present",
            packet["collection_boundary_notice"],
        )

    async def test_existing_report_is_unchanged_after_collection_claim_rejection(
        self,
    ) -> None:
        first = await self.service().investigate(
            DueDiligenceRequest(mint_address=MINT, network="mainnet-beta")
        )
        before = self.report_repository.get(
            first.due_diligence_id
        ).model_dump_json()
        draft = valid_draft()
        draft["limitations"] = ["No external data was fetched."]

        with self.assertRaises(InvalidAIResponseError):
            await self.service(provider=StubProvider(draft)).investigate(
                DueDiligenceRequest(
                    mint_address=MINT,
                    network="mainnet-beta",
                )
            )

        after = self.report_repository.get(
            first.due_diligence_id
        ).model_dump_json()
        self.assertEqual(before, after)
        self.assertEqual(self.report_repository.list().total, 1)

    async def test_devnet_never_calls_coingecko(self) -> None:
        settings = Settings(
            _env_file=None,
            database_path=self.database_path,
            solana_network="devnet",
            solana_rpc_url="https://api.devnet.solana.com",
            deepseek_api_key=None,
        )
        alert_repository = AlertRepository(self.database_path)
        service = DueDiligenceService(
            settings,
            alert_repository,
            IntelligenceRepository(alert_repository.database),
            DueDiligenceRepository(alert_repository.database),
            provider=StubProvider(),
            mint_inspector=StubInspector(result=mint_evidence(network="devnet")),
            holder_analyzer=StubHolderAnalyzer(
                result=holder_evidence(network="devnet")
            ),
            market_scanner=StubMarketScanner(result=market_evidence()),
        )

        report = await service.investigate(
            DueDiligenceRequest(mint_address=MINT, network="devnet")
        )

        self.assertEqual(service.market_scanner.calls, 0)
        coingecko = next(
            source
            for source in report.collection.sources
            if source.source == "coingecko_onchain"
        )
        self.assertEqual(coingecko.status, "not_evaluated")
        third_party = next(
            source
            for source in report.collection.sources
            if source.source == "third_party_intelligence"
        )
        self.assertEqual(third_party.status, "not_evaluated")
        self.assertTrue(
            any(
                "Mainnet Beta-only" in warning
                for warning in report.collection.warnings
            )
        )

    async def test_network_mismatch_is_rejected_before_collection(self) -> None:
        service = self.service()

        with self.assertRaises(DueDiligenceNetworkMismatchError):
            await service.investigate(
                DueDiligenceRequest(mint_address=MINT, network="devnet")
            )

        self.assertEqual(service.mint_inspector.calls, 0)
        self.assertEqual(service.market_scanner.calls, 0)

    async def test_solana_failure_retains_market_evidence(self) -> None:
        report = await self.service(
            inspector_error=SolanaRpcTimeoutError("RPC timed out.")
        ).investigate(
            DueDiligenceRequest(mint_address=MINT, network="mainnet-beta")
        )

        self.assertEqual(report.collection.status, "partial")
        self.assertIn(
            "EV-COINGECKO-TOKEN",
            {item.evidence_id for item in report.evidence_items},
        )
        self.assertNotIn(
            "EV-SOLANA-MINT",
            {item.evidence_id for item in report.evidence_items},
        )
        self.assertTrue(
            any(
                "solana_rpc_timeout" in warning
                for warning in report.collection.warnings
            )
        )

    async def test_partial_and_stale_market_data_remain_explicit(self) -> None:
        stale = datetime.now(timezone.utc) - timedelta(hours=2)
        report = await self.service(
            market=market_evidence(
                fetched_at=stale,
                include_pool=False,
                partial=True,
            )
        ).investigate(
            DueDiligenceRequest(mint_address=MINT, network="mainnet-beta")
        )

        self.assertGreaterEqual(report.collection.market_freshness_seconds or 0, 7000)
        self.assertTrue(
            any(
                "stale" in warning.lower()
                for warning in report.collection.warnings
            )
        )
        self.assertTrue(
            any(
                "market.market_cap_usd" in warning
                for warning in report.collection.warnings
            )
        )
        token_item = next(
            item
            for item in report.evidence_items
            if item.evidence_id == "EV-COINGECKO-TOKEN"
        )
        self.assertIsNone(token_item.data["price_usd"])

    async def test_watchtower_partial_evidence_is_not_comprehensive(self) -> None:
        report = await self.service().investigate(
            DueDiligenceRequest(mint_address=MINT, network="mainnet-beta")
        )

        self.assertFalse(report.collection.is_comprehensive)
        holder_source = next(
            source
            for source in report.collection.sources
            if source.source == "holder_analysis"
        )
        self.assertEqual(holder_source.status, "partial")
        self.assertTrue(
            any(
                "partial" in limitation.lower()
                or "largest" in limitation.lower()
                for limitation in [
                    *report.limitations,
                    *(
                        claim.claim
                        for claim in report.holder_concentration
                    ),
                ]
            )
        )

    async def test_invalid_citation_is_rejected_without_report_persistence(
        self,
    ) -> None:
        draft = valid_draft("EV-FABRICATED")

        with self.assertRaises(InvalidEvidenceReferenceError):
            await self.service(provider=StubProvider(draft)).investigate(
                DueDiligenceRequest(mint_address=MINT, network="mainnet-beta")
            )

        self.assertEqual(self.report_repository.list().total, 0)
        evaluations = self.alert_repository.list_evaluations()
        self.assertEqual(evaluations.total, 1)

    async def test_forbidden_verdict_and_malformed_content_are_rejected(
        self,
    ) -> None:
        draft = valid_draft()
        draft["investigation_summary"] = "This token is malicious."
        with self.assertRaises(InvalidAIResponseError):
            await self.service(provider=StubProvider(draft)).investigate(
                DueDiligenceRequest(mint_address=MINT, network="mainnet-beta")
            )
        with self.assertRaises(InvalidAIResponseError):
            await self.service(provider=StubProvider("{not-json")).investigate(
                DueDiligenceRequest(mint_address=MINT, network="mainnet-beta")
            )

    async def test_overall_deadline_is_enforced(self) -> None:
        settings = self.settings.model_copy(
            update={"due_diligence_timeout_seconds": 0.01}
        )
        service = DueDiligenceService(
            settings,
            self.alert_repository,
            self.intelligence_repository,
            self.report_repository,
            provider=SlowProvider(),
            mint_inspector=StubInspector(result=mint_evidence()),
            holder_analyzer=StubHolderAnalyzer(result=holder_evidence()),
            market_scanner=StubMarketScanner(result=market_evidence()),
        )

        with self.assertRaises(DueDiligenceTimeoutError):
            await service.investigate(
                DueDiligenceRequest(
                    mint_address=MINT,
                    network="mainnet-beta",
                )
            )

    async def test_repeated_investigations_are_immutable(self) -> None:
        service = self.service()
        first = await service.investigate(
            DueDiligenceRequest(mint_address=MINT, network="mainnet-beta")
        )
        second = await service.investigate(
            DueDiligenceRequest(mint_address=MINT, network="mainnet-beta")
        )
        history = self.report_repository.list(mint_address=MINT)

        self.assertNotEqual(first.due_diligence_id, second.due_diligence_id)
        self.assertEqual(history.total, 2)
        self.assertEqual(
            self.report_repository.get(first.due_diligence_id),
            first,
        )

    async def test_token_2022_and_no_alert_are_explicit(self) -> None:
        mint = mint_evidence(
            program="token-2022",
            mint_authority=None,
            include_extension=False,
        )
        mint.supply_raw = "0"
        market = market_evidence()
        market.liquidity.total_reserve_usd = Decimal("250000")
        market.trading_activity.volume_24h_usd = Decimal("0")
        report = await self.service(
            mint=mint,
            holders=None,
            market=market,
        ).investigate(
            DueDiligenceRequest(mint_address=MINT, network="mainnet-beta")
        )

        self.assertEqual(report.identity.token_program, "token-2022")
        self.assertEqual(report.correlated_alerts, [])
        self.assertTrue(
            any(
                "no correlated alerts" in warning
                for warning in next(
                    source.warnings
                    for source in report.collection.sources
                    if source.source == "persistent_alerts"
                )
            )
        )

    async def test_database_schema_and_api_round_trip(self) -> None:
        with self.alert_repository.database.connect() as connection:
            versions = [
                row["version"]
                for row in connection.execute(
                    "SELECT version FROM schema_migrations ORDER BY version"
                )
            ]
        self.assertEqual(versions, list(range(1, SCHEMA_VERSION + 1)))

        application = create_app(
            self.settings,
            alert_repository=self.alert_repository,
        )
        service = self.service()
        application.dependency_overrides[get_due_diligence_service] = (
            lambda: service
        )

        created = await request(
            application,
            "POST",
            "/api/v1/sentinel/due-diligence",
            json={"mint_address": MINT, "network": "mainnet-beta"},
        )
        report_id = created.json()["due_diligence_id"]
        detail = await request(
            application,
            "GET",
            f"/api/v1/sentinel/due-diligence/{report_id}",
        )
        listing = await request(
            application,
            "GET",
            f"/api/v1/sentinel/due-diligence?mint_address={MINT}",
        )

        self.assertEqual(created.status_code, 201)
        self.assertEqual(detail.status_code, 200)
        self.assertEqual(listing.status_code, 200)
        self.assertEqual(listing.json()["total"], 1)
        self.assertIn(
            "/api/v1/sentinel/due-diligence",
            application.openapi()["paths"],
        )
        self.assertNotIn("never-store-this", created.text)


class DueDiligencePacketTests(IsolatedAsyncioTestCase):
    async def test_packet_is_bounded_and_provenance_rich(self) -> None:
        market = market_evidence()
        market.top_pools = [
            market.top_pools[0].model_copy(
                update={"address": f"Pool{index:02d}" }
            )
            for index in range(20)
        ]
        holders = holder_evidence()
        alert_repository = AlertRepository(
            Path(tempfile.mkdtemp()) / "packet.db"
        )
        service = DueDiligenceService(
            Settings(
                _env_file=None,
                database_path=alert_repository.database.path,
                solana_network="mainnet-beta",
                solana_rpc_url=(
                    "https://solana-mainnet.g.alchemy.com/v2/test"
                ),
            ),
            alert_repository,
            IntelligenceRepository(alert_repository.database),
            DueDiligenceRepository(alert_repository.database),
            provider=StubProvider(),
            mint_inspector=StubInspector(result=mint_evidence()),
            holder_analyzer=StubHolderAnalyzer(result=holders),
            market_scanner=StubMarketScanner(result=market),
        )
        report = await service.investigate(
            DueDiligenceRequest(mint_address=MINT, network="mainnet-beta")
        )

        self.assertLessEqual(len(report.evidence_items), 36)
        self.assertLessEqual(len(json.dumps(report.model_dump(mode="json"))), 120_000)
        for item in report.evidence_items:
            self.assertTrue(item.source)
            self.assertTrue(item.retrieved_at)
            self.assertEqual(item.network, "mainnet-beta")
