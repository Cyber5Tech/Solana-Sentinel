from datetime import datetime, timezone
from decimal import Decimal
from types import SimpleNamespace
from unittest import IsolatedAsyncioTestCase

from config import Settings
from detection.engine import DetectionEngine
from watchtower.errors import SolanaRpcTimeoutError

MINT = "So11111111111111111111111111111111111111112"


def settings() -> Settings:
    return Settings(
        _env_file=None,
        solana_network="mainnet-beta",
        solana_rpc_url=(
            "https://solana-mainnet.g.alchemy.com/v2/example-only"
        ),
        holder_analysis_timeout_seconds=100,
    )


def mint_evidence() -> SimpleNamespace:
    return SimpleNamespace(
        mint_authority=SimpleNamespace(status="revoked", address=None),
        freeze_authority=SimpleNamespace(status="revoked", address=None),
        account=SimpleNamespace(token_program="spl-token"),
        extensions=[],
        inspected_at=datetime.now(timezone.utc),
        is_native_mint=False,
        supply_raw="1000000",
    )


class CountingInspector:
    def __init__(self, result=None, error=None) -> None:
        self.calls = 0
        self.result = result
        self.error = error

    async def inspect(self, mint_address: str):
        self.calls += 1
        if self.error is not None:
            raise self.error
        return self.result


class CapturingHolderAnalyzer:
    def __init__(self, result=None, error=None) -> None:
        self.calls = 0
        self.mint_evidence = None
        self.result = result
        self.error = error

    async def analyze(self, mint_address: str, *, mint_evidence=None):
        self.calls += 1
        self.mint_evidence = mint_evidence
        if self.error is not None:
            raise self.error
        return self.result


class CapturingMarketScanner:
    def __init__(self, result) -> None:
        self.calls = 0
        self.result = result

    async def scan(self, mint_address: str):
        self.calls += 1
        return self.result


class DetectionEngineTests(IsolatedAsyncioTestCase):
    async def test_detection_reuses_mint_evidence_for_holder_analysis(
        self,
    ) -> None:
        mint = mint_evidence()
        inspector = CountingInspector(result=mint)
        holders = CapturingHolderAnalyzer(
            result=SimpleNamespace(
                supply_status="available",
                owners=[],
                observed_at=datetime.now(timezone.utc),
            )
        )
        engine = DetectionEngine(
            settings(),
            mint_inspector=inspector,
            holder_analyzer=holders,
        )

        response = await engine.evaluate(MINT)

        self.assertEqual(inspector.calls, 1)
        self.assertEqual(holders.calls, 1)
        self.assertIs(holders.mint_evidence, mint)
        self.assertTrue(response.evidence.holder_analysis_available)
        self.assertEqual(response.evidence.holder_coverage, "partial")

    async def test_holder_timeout_is_insufficient_explicit_evidence(self) -> None:
        inspector = CountingInspector(result=mint_evidence())
        holders = CapturingHolderAnalyzer(
            error=SolanaRpcTimeoutError("Solana RPC timed out.")
        )
        engine = DetectionEngine(
            settings(),
            mint_inspector=inspector,
            holder_analyzer=holders,
        )

        response = await engine.evaluate(MINT)

        self.assertFalse(response.evidence.holder_analysis_available)
        self.assertEqual(response.evidence.holder_coverage, "unavailable")
        self.assertTrue(
            any(
                "solana_rpc_timeout" in warning
                for warning in response.evidence.data_warnings
            )
        )
        concentration = next(
            result
            for result in response.rule_results
            if result.rule_id == "HOLDER_CONCENTRATION"
        )
        self.assertEqual(concentration.status, "insufficient_data")
        self.assertEqual(response.alerts, [])

    async def test_partial_holder_analysis_remains_explicitly_partial(
        self,
    ) -> None:
        holder_result = SimpleNamespace(
            supply_status="available",
            observed_at=datetime.now(timezone.utc),
            owners=[
                SimpleNamespace(
                    owner_resolved=True,
                    owner_address="Owner111",
                    percentage_of_verified_supply=10,
                    balance_ui="10",
                    token_account_count=1,
                )
            ],
        )
        engine = DetectionEngine(
            settings(),
            mint_inspector=CountingInspector(result=mint_evidence()),
            holder_analyzer=CapturingHolderAnalyzer(result=holder_result),
        )

        response = await engine.evaluate(MINT)

        self.assertEqual(response.evidence.holder_coverage, "partial")
        concentration = next(
            result
            for result in response.rule_results
            if result.rule_id == "HOLDER_CONCENTRATION"
        )
        self.assertEqual(concentration.evidence_completeness, "partial")

    async def test_native_mint_skips_unnecessary_holder_scan(self) -> None:
        native = mint_evidence()
        native.is_native_mint = True
        native.supply_raw = "0"
        holders = CapturingHolderAnalyzer(
            result=SimpleNamespace(
                supply_status="native-mint",
                owners=[],
                observed_at=datetime.now(timezone.utc),
            )
        )
        engine = DetectionEngine(
            settings(),
            mint_inspector=CountingInspector(result=native),
            holder_analyzer=holders,
        )

        response = await engine.evaluate(MINT)

        self.assertEqual(holders.calls, 0)
        self.assertTrue(
            any(
                "verified supply is native-mint" in warning
                for warning in response.evidence.data_warnings
            )
        )

    async def test_native_mint_skip_does_not_misindex_market_result(
        self,
    ) -> None:
        native = mint_evidence()
        native.is_native_mint = True
        native.supply_raw = "0"
        market = SimpleNamespace(
            fetched_at=datetime.now(timezone.utc),
            liquidity=SimpleNamespace(total_reserve_usd=Decimal("1000000")),
            trading_activity=SimpleNamespace(volume_24h_usd=Decimal("0")),
        )
        scanner = CapturingMarketScanner(result=market)
        engine = DetectionEngine(
            Settings(
                _env_file=None,
                solana_network="mainnet-beta",
                solana_rpc_url=(
                    "https://solana-mainnet.g.alchemy.com/v2/example-only"
                ),
            ),
            mint_inspector=CountingInspector(result=native),
            holder_analyzer=CapturingHolderAnalyzer(),
            market_scanner=scanner,
        )

        response = await engine.evaluate(MINT)

        self.assertEqual(scanner.calls, 1)
        self.assertTrue(response.evidence.market_data_available)
        self.assertFalse(response.evidence.holder_analysis_available)
