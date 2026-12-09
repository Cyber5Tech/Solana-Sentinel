import asyncio
from datetime import datetime, timezone
from urllib.parse import urlsplit

from api.schemas.detection import DetectionEvidenceSnapshot, DetectionResponse
from api.schemas.mint_inspection import MintInspectionResponse
from config import Settings
from watchtower.errors import WatchtowerError
from watchtower.holder_analysis import HolderAnalysisService
from watchtower.mint_inspector import SolanaMintInspector
from watchtower.scanner import TokenScanner

from .rules import DetectionContext, deduplicate_alerts, evaluate_rules


class DetectionEngine:
    """Collect Watchtower evidence and run deterministic rules."""

    def __init__(
        self,
        settings: Settings,
        mint_inspector: SolanaMintInspector | None = None,
        holder_analyzer: HolderAnalysisService | None = None,
        market_scanner: TokenScanner | None = None,
    ) -> None:
        self.settings = settings
        self.mint_inspector = mint_inspector or SolanaMintInspector(settings)
        self.holder_analyzer = holder_analyzer or HolderAnalysisService(
            settings,
            mint_inspector=self.mint_inspector,
        )
        self.market_scanner = market_scanner or TokenScanner(settings)

    async def evaluate(self, mint_address: str) -> DetectionResponse:
        """Evaluate current evidence while preserving the existing contract."""

        return await self._evaluate(mint_address)

    async def evaluate_with_mint_evidence(
        self,
        mint_address: str,
        mint_evidence: MintInspectionResponse,
    ) -> DetectionResponse:
        """Evaluate using a just-inspected mint snapshot without re-fetching."""

        return await self._evaluate(mint_address, mint_evidence)

    def evaluate_collected_evidence(
        self,
        mint_address: str,
        *,
        mint_evidence: MintInspectionResponse | None,
        holder_evidence=None,
        market_evidence=None,
        source_errors: dict[str, str] | None = None,
    ) -> DetectionResponse:
        """Evaluate already-collected evidence without issuing provider calls."""

        return self._build_response(
            mint_address=mint_address,
            mint_evidence=mint_evidence,
            holder_evidence=holder_evidence,
            market_evidence=market_evidence,
            source_errors=dict(source_errors or {}),
        )

    async def _evaluate(
        self,
        mint_address: str,
        mint_evidence: MintInspectionResponse | None = None,
    ) -> DetectionResponse:
        source_errors: dict[str, str] = {}
        mint_result = (
            mint_evidence
            if mint_evidence is not None
            else await _capture_error(
                "mint",
                self.mint_inspector.inspect(mint_address),
                source_errors,
            )
        )
        tasks = []
        supports_concentration = _supports_holder_analysis(mint_result)
        holder_requested = supports_concentration
        if holder_requested:
            tasks.append(
                _capture_error(
                    "holders",
                    self.holder_analyzer.analyze(
                        mint_address,
                        mint_evidence=mint_result,
                    ),
                    source_errors,
                )
            )
        include_market = self.settings.solana_network == "mainnet-beta"
        if include_market:
            tasks.append(
                _capture_error(
                    "market",
                    self.market_scanner.scan(mint_address),
                    source_errors,
                )
            )

        results = await asyncio.gather(*tasks) if tasks else []
        result_index = 0
        holders = None
        if holder_requested:
            holders = results[result_index]
            result_index += 1
        market = results[result_index] if include_market else None
        return self._build_response(
            mint_address=mint_address,
            mint_evidence=mint_result,
            holder_evidence=holders,
            market_evidence=market,
            source_errors=source_errors,
        )

    def _build_response(
        self,
        *,
        mint_address: str,
        mint_evidence: MintInspectionResponse | None,
        holder_evidence,
        market_evidence,
        source_errors: dict[str, str],
    ) -> DetectionResponse:
        supports_concentration = _supports_holder_analysis(mint_evidence)
        if not supports_concentration and "holders" not in source_errors:
            source_errors["holders"] = (
                "holder concentration not evaluated because verified supply "
                "is native-mint or zero-valued"
                if mint_evidence is not None
                else (
                    "mint evidence unavailable; holder analysis was not "
                    "requested"
                )
            )
        if supports_concentration and holder_evidence is None:
            source_errors.setdefault(
                "holders",
                "holder concentration evidence was not available",
            )

        include_market = self.settings.solana_network == "mainnet-beta"
        market = market_evidence if include_market else None
        if not include_market:
            source_errors["market"] = (
                "CoinGecko market evidence is not evaluated against a "
                "non-mainnet RPC network."
            )
        elif market is None:
            source_errors.setdefault(
                "market",
                "CoinGecko market evidence was not available",
            )

        observed_at = datetime.now(timezone.utc)
        rpc_host = urlsplit(self.settings.solana_rpc_url).hostname or "unknown"
        context = DetectionContext(
            settings=self.settings,
            mint_address=mint_address,
            network=self.settings.solana_network,
            rpc_host=rpc_host,
            observed_at=observed_at,
            mint=mint_evidence,
            holders=holder_evidence,
            market=market,
            source_errors=source_errors,
        )
        outcomes = evaluate_rules(context)
        alerts, duplicate_count = deduplicate_alerts(
            [outcome.alert for outcome in outcomes if outcome.alert is not None]
        )
        rule_results = [outcome.result for outcome in outcomes]

        if alerts:
            overall_status = "alerts_present"
        elif any(
            result.status in {"insufficient_data", "not_evaluated", "stale"}
            for result in rule_results
        ):
            overall_status = "insufficient_data"
        else:
            overall_status = "no_alerts"

        return DetectionResponse(
            mint_address=mint_address,
            network=self.settings.solana_network,
            rpc_host=rpc_host,
            observed_at=observed_at,
            overall_status=overall_status,
            alerts=alerts,
            rule_results=rule_results,
            evidence=DetectionEvidenceSnapshot(
                mint_available=mint_evidence is not None,
                holder_analysis_available=holder_evidence is not None,
                market_data_available=market is not None,
                holder_coverage=(
                    "partial"
                    if holder_evidence is not None
                    else "unavailable"
                ),
                market_network_matches=include_market,
                data_warnings=[
                    f"{source}: {message}"
                    for source, message in source_errors.items()
                ],
            ),
            deduplicated_alert_count=duplicate_count,
        )


def _supports_holder_analysis(
    mint_evidence: MintInspectionResponse | None,
) -> bool:
    return (
        mint_evidence is not None
        and not mint_evidence.is_native_mint
        and mint_evidence.supply_raw not in {None, "0"}
    )


async def _capture_error(
    source: str,
    awaitable,
    errors: dict[str, str],
):
    try:
        return await awaitable
    except WatchtowerError as error:
        errors[source] = f"{error.code}: {error.message}"
        return None
    except Exception:
        errors[source] = "unexpected evidence retrieval failure"
        return None
