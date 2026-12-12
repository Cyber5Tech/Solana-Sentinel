import base64
import json
import struct
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from decimal import Decimal
from typing import AsyncIterator, Callable
from unittest import IsolatedAsyncioTestCase

import httpx

from api.schemas.mint_inspection import (
    AuthorityState,
    InspectedAccount,
    MintInspectionResponse,
    MintInspectionSource,
)
from api.watchtower import get_holder_analysis_service
from config import Settings
from main import create_app
from watchtower.holder_analysis import HolderAnalysisService
from watchtower.mint_inspector import (
    SPL_TOKEN_PROGRAM_ID,
    TOKEN_2022_PROGRAM_ID,
    SolanaMintInspector,
)

MINT = "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v"
NATIVE_MINT = "So11111111111111111111111111111111111111112"
OWNER_A = "11111111111111111111111111111111"
OWNER_B = "TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA"
ACCOUNT_1 = "4zMMC9srt5Ri5X14GAgXhaHii3GnPAEERYPJgZJDncDU"
ACCOUNT_2 = "9pan9bMn5HatX4EJdBwg9VgCa7Uz5HL8N1m5D3NdXejP"
ACCOUNT_3 = "ATokenGPvbdGVxr1b2hvZbsiqW5xWH25efTNsLJA8knL"


def coption() -> bytes:
    return struct.pack("<I", 0) + bytes(32)


def mint_data(supply: int = 1000, decimals: int = 0) -> bytes:
    return (
        coption()
        + struct.pack("<Q", supply)
        + struct.pack("<B", decimals)
        + struct.pack("<B", 1)
        + coption()
    )


def account_info_response(data: bytes, owner: str) -> dict:
    return {
        "jsonrpc": "2.0",
        "id": 1,
        "result": {
            "context": {"slot": 100},
            "value": {
                "data": [base64.b64encode(data).decode("ascii"), "base64"],
                "executable": False,
                "lamports": 1000000,
                "owner": owner,
                "rentEpoch": 0,
                "space": len(data),
            },
        },
    }


def owner_account(mint: str, owner: str | None) -> dict:
    info = {"mint": mint}
    if owner is not None:
        info["owner"] = owner
    return {
        "data": {
            "program": "spl-token",
            "parsed": {"info": info, "type": "account"},
            "space": 165,
        },
        "executable": False,
        "lamports": 2039280,
        "owner": SPL_TOKEN_PROGRAM_ID,
        "rentEpoch": 0,
        "space": 165,
    }


def largest_accounts_response(entries: list[tuple[str, int]]) -> dict:
    return {
        "jsonrpc": "2.0",
        "id": 1,
        "result": {
            "context": {"slot": 200},
            "value": [
                {
                    "address": address,
                    "amount": str(amount),
                    "decimals": 0,
                    "uiAmount": amount,
                    "uiAmountString": str(amount),
                }
                for address, amount in entries
            ],
        },
    }


def multiple_accounts_response(values: list[dict | None]) -> dict:
    return {
        "jsonrpc": "2.0",
        "id": 1,
        "result": {"context": {"slot": 201}, "value": values},
    }


@asynccontextmanager
async def test_client(
    handler: Callable[[httpx.Request], httpx.Response],
    *,
    mint_inspector: SolanaMintInspector | None = None,
) -> AsyncIterator[httpx.AsyncClient]:
    settings = Settings(
        _env_file=None,
        log_level="CRITICAL",
        solana_network="mainnet-beta",
        solana_rpc_url="https://api.mainnet-beta.solana.com",
        solana_rpc_timeout_seconds=5,
    )
    upstream_client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    inspector = mint_inspector or SolanaMintInspector(
        settings,
        client=upstream_client,
    )
    service = HolderAnalysisService(
        settings,
        client=upstream_client,
        mint_inspector=inspector,
    )
    application = create_app(settings)
    application.dependency_overrides[get_holder_analysis_service] = lambda: service

    try:
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(
                app=application,
                raise_app_exceptions=False,
            ),
            base_url="http://testserver",
        ) as client:
            yield client
    finally:
        await upstream_client.aclose()


def holder_handler(
    *,
    supplied_mint: str = MINT,
    supply: int = 1000,
    program: str = SPL_TOKEN_PROGRAM_ID,
    accounts: list[tuple[str, int]] | None = None,
    owners: list[str | None] | None = None,
    owner_values_override: list[dict | None] | None = None,
) -> Callable[[httpx.Request], httpx.Response]:
    accounts = accounts or [
        (ACCOUNT_1, 500),
        (ACCOUNT_2, 300),
        (ACCOUNT_3, 200),
    ]
    owners = owners if owners is not None else [OWNER_A, OWNER_A, OWNER_B]

    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        method = body["method"]

        if method == "getAccountInfo":
            return httpx.Response(
                200,
                json=account_info_response(mint_data(supply), program),
            )
        if method == "getTokenLargestAccounts":
            return httpx.Response(200, json=largest_accounts_response(accounts))
        if method == "getMultipleAccounts":
            values = owner_values_override or [
                owner_account(supplied_mint, owner) for owner in owners
            ]
            return httpx.Response(200, json=multiple_accounts_response(values))
        return httpx.Response(500)

    return handler


class HolderAnalysisTests(IsolatedAsyncioTestCase):
    async def test_aggregates_accounts_by_actual_owner(self) -> None:
        async with test_client(holder_handler()) as client:
            response = await client.post(
                "/api/v1/watchtower/holders",
                json={"mint_address": MINT},
            )

        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload["coverage"]["token_accounts_returned"], 3)
        self.assertEqual(payload["coverage"]["unique_owners_resolved"], 2)
        self.assertFalse(payload["coverage"]["is_comprehensive"])
        self.assertEqual(payload["source_slots"]["mint_account"], 100)
        self.assertEqual(payload["source_slots"]["largest_accounts"], 200)
        self.assertEqual(payload["source_slots"]["owner_resolution"], 201)
        self.assertEqual(payload["owners"][0]["owner_address"], OWNER_A)
        self.assertEqual(payload["owners"][0]["token_account_count"], 2)
        self.assertEqual(payload["owners"][0]["balance_raw"], "800")
        self.assertEqual(
            Decimal(payload["owners"][0]["percentage_of_verified_supply"]),
            Decimal("80"),
        )
        self.assertEqual(
            Decimal(payload["owners"][1]["percentage_of_verified_supply"]),
            Decimal("20"),
        )
        self.assertEqual(
            [Decimal(item["percentage_of_verified_supply"]) for item in payload["largest_accounts"]],
            [Decimal("50"), Decimal("30"), Decimal("20")],
        )

    async def test_missing_owner_data_is_partial_and_not_guessed(self) -> None:
        async with test_client(
            holder_handler(
                owners=[OWNER_A, None, OWNER_B],
                owner_values_override=[
                    owner_account(MINT, OWNER_A),
                    None,
                    owner_account(MINT, OWNER_B),
                ],
            )
        ) as client:
            response = await client.post(
                "/api/v1/watchtower/holders",
                json={"mint_address": MINT},
            )

        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload["coverage"]["token_accounts_unresolved"], 1)
        unknown = next(owner for owner in payload["owners"] if not owner["owner_resolved"])
        self.assertIsNone(unknown["owner_address"])
        self.assertIsNone(unknown["percentage_of_verified_supply"])
        self.assertTrue(payload["warnings"])

    async def test_zero_supply_omits_percentages(self) -> None:
        async with test_client(holder_handler(supply=0)) as client:
            response = await client.post(
                "/api/v1/watchtower/holders",
                json={"mint_address": MINT},
            )

        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload["supply_status"], "zero")
        self.assertIsNone(payload["largest_accounts"][0]["percentage_of_verified_supply"])

    async def test_native_mint_omits_percentages(self) -> None:
        async with test_client(
            holder_handler(
                supplied_mint=NATIVE_MINT,
                supply=0,
            )
        ) as client:
            response = await client.post(
                "/api/v1/watchtower/holders",
                json={"mint_address": NATIVE_MINT},
            )

        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload["supply_status"], "native-mint")
        self.assertIn("native token accounts", payload["supply_note"])
        self.assertIsNone(payload["owners"][0]["percentage_of_verified_supply"])

    async def test_supports_token_2022_accounts(self) -> None:
        async with test_client(
            holder_handler(program=TOKEN_2022_PROGRAM_ID)
        ) as client:
            response = await client.post(
                "/api/v1/watchtower/holders",
                json={"mint_address": MINT},
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["token_program"], "token-2022")

    async def test_largest_accounts_rate_limit_returns_429(self) -> None:
        def handler(request: httpx.Request) -> httpx.Response:
            body = json.loads(request.content)
            if body["method"] == "getAccountInfo":
                return httpx.Response(
                    200,
                    json=account_info_response(mint_data(), SPL_TOKEN_PROGRAM_ID),
                )
            return httpx.Response(
                429,
                headers={"Retry-After": "1"},
                json={"error": "rate limited"},
            )

        async with test_client(handler) as client:
            response = await client.post(
                "/api/v1/watchtower/holders",
                json={"mint_address": MINT},
            )

        self.assertEqual(response.status_code, 429)
        self.assertLessEqual(int(response.headers["retry-after"]), 1)

    async def test_unavailable_supply_omits_percentages(self) -> None:
        class UnavailableSupplyInspector:
            async def inspect(self, mint_address: str) -> MintInspectionResponse:
                return MintInspectionResponse(
                    account=InspectedAccount(
                        address=mint_address,
                        owner_program_id=SPL_TOKEN_PROGRAM_ID,
                        token_program="spl-token",
                        lamports=1,
                        space=82,
                        executable=False,
                        slot=100,
                    ),
                    mint_authority=AuthorityState(status="revoked"),
                    freeze_authority=AuthorityState(status="revoked"),
                    decimals=0,
                    is_initialized=True,
                    supply_raw=None,
                    supply_ui=None,
                    is_native_mint=False,
                    supply_semantics="standard-mint-supply",
                    supply_note="Supply unavailable.",
                    extensions=[],
                    source=MintInspectionSource(
                        network="mainnet-beta",
                        rpc_host="api.mainnet-beta.solana.com",
                    ),
                    inspected_at=datetime.now(timezone.utc),
                )

        async with test_client(
            holder_handler(),
            mint_inspector=UnavailableSupplyInspector(),
        ) as client:
            response = await client.post(
                "/api/v1/watchtower/holders",
                json={"mint_address": MINT},
            )

        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload["supply_status"], "unavailable")
        self.assertIsNone(payload["largest_accounts"][0]["percentage_of_verified_supply"])
