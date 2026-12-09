import hashlib
import json
from dataclasses import dataclass, field
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any

from api.schemas.detection import DetectionAlert, RuleResult
from api.schemas.holder_analysis import HolderAnalysisResponse
from api.schemas.mint_inspection import MintInspectionResponse
from api.schemas.watchtower import TokenScanResponse
from config import Settings

REVIEW_EXTENSIONS = {
    "MintCloseAuthority",
    "PermanentDelegate",
    "TransferHook",
    "ConfidentialTransferMint",
    "ConfidentialMintBurn",
    "NonTransferable",
    "Pausable",
    "PermissionedBurn",
    "DefaultAccountState",
    "TransferFeeConfig",
}


@dataclass
class DetectionContext:
    settings: Settings
    mint_address: str
    network: str
    rpc_host: str
    observed_at: datetime
    mint: MintInspectionResponse | None = None
    holders: HolderAnalysisResponse | None = None
    market: TokenScanResponse | None = None
    source_errors: dict[str, str] = field(default_factory=dict)


@dataclass
class RuleOutcome:
    result: RuleResult
    alert: DetectionAlert | None = None


def evaluate_rules(context: DetectionContext) -> list[RuleOutcome]:
    return [
        evaluate_mint_authority(context),
        evaluate_freeze_authority(context),
        evaluate_holder_concentration(context),
        evaluate_liquidity_risk(context),
        evaluate_trading_anomaly(context),
        evaluate_extensions(context),
    ]


def evaluate_mint_authority(context: DetectionContext) -> RuleOutcome:
    rule_id, version, title = (
        "ACTIVE_MINT_AUTHORITY",
        "1.1.0",
        "Active mint authority",
    )
    if context.mint is None:
        return _missing(rule_id, version, title, "Mint authority evidence is unavailable.")

    age = _evidence_age_seconds(context.observed_at, context.mint.inspected_at)
    if age is None:
        return _insufficient(
            rule_id,
            version,
            title,
            "Mint authority evidence freshness could not be established.",
            "partial",
        )
    if age > context.settings.solana_evidence_max_age_seconds:
        return _stale(
            rule_id,
            version,
            title,
            f"Mint authority evidence is {age} seconds old.",
        )

    authority = context.mint.mint_authority
    if not _authority_state_is_consistent(authority):
        return _insufficient(
            rule_id,
            version,
            title,
            "Mint authority state is unknown or incomplete.",
            "partial",
        )
    if authority.status == "revoked":
        return _clear(rule_id, version, title, "Mint authority is revoked.")

    return _alert_outcome(
        context,
        rule_id,
        version,
        title,
        "medium",
        "Mint authority is active",
        "The mint can issue additional tokens while this authority remains active.",
        {"mint_authority": authority.address, "status": authority.status},
        ["An active mint authority permits future supply changes."],
        "Solana JSON-RPC mint account",
        "complete",
    )


def evaluate_freeze_authority(context: DetectionContext) -> RuleOutcome:
    rule_id, version, title = (
        "ACTIVE_FREEZE_AUTHORITY",
        "1.1.0",
        "Active freeze authority",
    )
    if context.mint is None:
        return _missing(rule_id, version, title, "Freeze authority evidence is unavailable.")

    age = _evidence_age_seconds(context.observed_at, context.mint.inspected_at)
    if age is None:
        return _insufficient(
            rule_id,
            version,
            title,
            "Freeze authority evidence freshness could not be established.",
            "partial",
        )
    if age > context.settings.solana_evidence_max_age_seconds:
        return _stale(
            rule_id,
            version,
            title,
            f"Freeze authority evidence is {age} seconds old.",
        )

    authority = context.mint.freeze_authority
    if not _authority_state_is_consistent(authority):
        return _insufficient(
            rule_id,
            version,
            title,
            "Freeze authority state is unknown or incomplete.",
            "partial",
        )
    if authority.status == "revoked":
        return _clear(rule_id, version, title, "Freeze authority is revoked.")

    return _alert_outcome(
        context,
        rule_id,
        version,
        title,
        "medium",
        "Freeze authority is active",
        "The authority can freeze token accounts while the privilege remains active.",
        {"freeze_authority": authority.address, "status": authority.status},
        ["Freeze authority is a control capability, not evidence of malicious behavior."],
        "Solana JSON-RPC mint account",
        "complete",
    )


def evaluate_holder_concentration(context: DetectionContext) -> RuleOutcome:
    rule_id, version, title = (
        "HOLDER_CONCENTRATION",
        "1.1.0",
        "Holder concentration",
    )
    holders = context.holders
    if holders is None:
        return _missing(rule_id, version, title, "Holder-analysis evidence is unavailable.")

    age = _evidence_age_seconds(context.observed_at, holders.observed_at)
    if age is None:
        return _insufficient(
            rule_id,
            version,
            title,
            "Holder-analysis freshness could not be established.",
            "partial",
        )
    if age > context.settings.solana_evidence_max_age_seconds:
        return _stale(
            rule_id,
            version,
            title,
            f"Holder-analysis evidence is {age} seconds old.",
            "partial",
        )

    if holders.supply_status != "available":
        return _insufficient(
            rule_id,
            version,
            title,
            f"Verified supply is not available ({holders.supply_status}).",
            "partial",
        )

    candidates = [
        owner
        for owner in holders.owners
        if owner.owner_resolved
        and owner.percentage_of_verified_supply is not None
    ]
    if not candidates:
        return _insufficient(
            rule_id,
            version,
            title,
            "No resolved owner had a valid verified-supply percentage.",
            "partial",
        )

    owner = max(
        candidates,
        key=lambda item: item.percentage_of_verified_supply or Decimal(0),
    )
    share = owner.percentage_of_verified_supply or Decimal(0)
    settings = context.settings
    if share >= Decimal(str(settings.holder_concentration_critical_percent)):
        severity = "high"
    elif share >= Decimal(str(settings.holder_concentration_warning_percent)):
        severity = "medium"
    else:
        return _clear(
            rule_id,
            version,
            title,
            "No returned resolved owner crossed the concentration threshold.",
            "partial",
        )

    return _alert_outcome(
        context,
        rule_id,
        version,
        title,
        severity,
        "Large owner concentration in returned accounts",
        "A resolved owner in the partial largest-account dataset controls a material share of verified supply.",
        {
            "owner_address": owner.owner_address,
            "owner_balance_ui": owner.balance_ui,
            "owner_share_percent": str(share),
            "token_accounts_aggregated": owner.token_account_count,
            "dataset_is_comprehensive": False,
        },
        [
            "This is not a complete holder census or an exhaustive top-owner ranking.",
            "The percentage applies only to the RPC-returned largest accounts.",
        ],
        "Solana JSON-RPC largest token accounts",
        "partial",
    )


def evaluate_liquidity_risk(context: DetectionContext) -> RuleOutcome:
    rule_id, version, title = (
        "LIQUIDITY_RISK",
        "1.1.0",
        "Observed liquidity",
    )
    if context.network != "mainnet-beta":
        return _not_evaluated(
            rule_id,
            version,
            title,
            "CoinGecko Onchain market evidence is not mapped to the configured non-mainnet RPC network.",
        )
    if context.market is None:
        return _missing(rule_id, version, title, "Market liquidity evidence is unavailable.")

    completeness = _market_completeness(context.market)
    age = _market_age_seconds(context)
    if age is None:
        return _insufficient(
            rule_id,
            version,
            title,
            "Market-data freshness could not be established.",
            "partial",
        )
    if age > context.settings.market_data_max_age_seconds:
        return _stale(
            rule_id,
            version,
            title,
            f"Market data is {age} seconds old.",
            completeness,
        )

    reserve = context.market.liquidity.total_reserve_usd
    if reserve is None:
        return _insufficient(
            rule_id,
            version,
            title,
            "Aggregate token reserve is unavailable.",
            "partial",
        )

    settings = context.settings
    if reserve <= Decimal(str(settings.liquidity_critical_usd)):
        severity = "high"
    elif reserve <= Decimal(str(settings.liquidity_warning_usd)):
        severity = "medium"
    else:
        return _clear(
            rule_id,
            version,
            title,
            "Observed aggregate token reserve is above configured thresholds.",
            completeness,
        )

    return _alert_outcome(
        context,
        rule_id,
        version,
        title,
        severity,
        "Low observed aggregate token reserve",
        "The current aggregate token reserve is at or below an explicit configured threshold.",
        {
            "total_reserve_usd": str(reserve),
            "warning_threshold_usd": settings.liquidity_warning_usd,
            "critical_threshold_usd": settings.liquidity_critical_usd,
            "market_data_age_seconds": age,
        },
        ["No historical liquidity comparison is available, so withdrawal is not inferred."],
        "CoinGecko Onchain DEX API",
        completeness,
    )


def evaluate_trading_anomaly(context: DetectionContext) -> RuleOutcome:
    rule_id, version, title = (
        "TRADING_ANOMALY",
        "1.2.0",
        "Trading activity intelligence",
    )
    if context.network != "mainnet-beta":
        return _not_evaluated(
            rule_id,
            version,
            title,
            "Trading evidence is not mapped to the configured non-mainnet RPC network.",
        )
    if context.market is None:
        return _missing(rule_id, version, title, "Trading evidence is unavailable.")

    completeness = _market_completeness(context.market)
    age = _market_age_seconds(context)
    if age is None:
        return _insufficient(
            rule_id,
            version,
            title,
            "Market-data freshness could not be established.",
            "partial",
        )
    if age > context.settings.market_data_max_age_seconds:
        return _stale(
            rule_id,
            version,
            title,
            f"Market data is {age} seconds old.",
            completeness,
        )

    volume = context.market.trading_activity.volume_24h_usd
    if volume is None:
        return _insufficient(
            rule_id,
            version,
            title,
            "24-hour trading volume is unavailable.",
            "partial",
        )

    liquidity = context.market.liquidity.total_reserve_usd
    ratio = (
        volume / liquidity
        if liquidity is not None and liquidity > 0
        else None
    )
    baseline = getattr(
        context.market.trading_activity,
        "volume_baseline",
        None,
    )
    history_fetch_age = (
        _evidence_age_seconds(context.observed_at, baseline.fetched_at)
        if baseline is not None
        else None
    )
    history_latest_age = (
        _evidence_age_seconds(
            context.observed_at,
            baseline.latest_observation_at,
        )
        if baseline is not None
        else None
    )
    history_complete = (
        baseline is not None
        and baseline.observation_count
        >= context.settings.trading_history_min_observations
        and baseline.baseline_volume_24h_usd is not None
        and baseline.baseline_volume_24h_usd > 0
        and history_fetch_age is not None
        and history_fetch_age <= context.settings.market_data_max_age_seconds
        and history_latest_age is not None
        and history_latest_age
        <= context.settings.trading_history_max_age_seconds
    )
    history_stale = (
        (
            history_fetch_age is not None
            and history_fetch_age
            > context.settings.market_data_max_age_seconds
        )
        or (
            history_latest_age is not None
            and history_latest_age
            > context.settings.trading_history_max_age_seconds
        )
    )
    baseline_pool = next(
        (
            pool
            for pool in (getattr(context.market, "top_pools", None) or [])
            if baseline is not None
            and pool.address == baseline.pool_address
        ),
        None,
    )
    historical_current_volume = (
        baseline_pool.volume_24h_usd
        if baseline_pool is not None
        else None
    )
    history_complete = (
        history_complete
        and historical_current_volume is not None
    )
    deviation = (
        historical_current_volume / baseline.baseline_volume_24h_usd
        if history_complete
        and baseline is not None
        and historical_current_volume is not None
        and baseline.baseline_volume_24h_usd is not None
        else None
    )

    deviation_threshold = Decimal(
        str(context.settings.trading_volume_deviation_multiplier)
    )
    warning_ratio = Decimal(
        str(context.settings.trading_volume_to_liquidity_warning_ratio)
    )
    critical_ratio = Decimal(
        str(context.settings.trading_volume_to_liquidity_critical_ratio)
    )
    absolute_context = Decimal(
        str(context.settings.trading_volume_threshold_usd)
    )
    history_elevated = (
        deviation is not None and deviation >= deviation_threshold
    )
    ratio_warning = ratio is not None and ratio >= warning_ratio
    ratio_critical = ratio is not None and ratio >= critical_ratio
    evidence_completeness = (
        "partial"
        if completeness == "partial" or not history_complete or ratio is None
        else "complete"
    )

    if history_elevated and ratio_critical:
        severity = "high"
    elif history_elevated or ratio_critical:
        severity = "medium"
    elif ratio_warning:
        severity = "low"
    else:
        if history_complete and ratio is not None:
            return _clear(
                rule_id,
                version,
                title,
                "No configured historical-deviation or turnover signal was observed.",
                evidence_completeness,
            )
        if history_stale:
            return _stale(
                rule_id,
                version,
                title,
                "Historical volume evidence is stale.",
                "partial",
            )
        return _insufficient(
            rule_id,
            version,
            title,
            _trading_insufficient_reason(
                baseline_observation_count=(
                    baseline.observation_count
                    if baseline is not None
                    else None
                ),
                minimum_observations=(
                    context.settings.trading_history_min_observations
                ),
                liquidity_available=ratio is not None,
                absolute_volume=volume,
                absolute_threshold=absolute_context,
            ),
            "partial",
        )

    triggered_conditions = []
    if history_elevated:
        triggered_conditions.append("historical_volume_deviation")
    if ratio_warning:
        triggered_conditions.append("volume_to_liquidity_turnover")

    if history_elevated and ratio_warning:
        alert_title = "Trading activity elevated across independent signals"
        description = (
            "Current 24-hour volume is elevated versus the completed-day "
            "historical median and relative to available aggregate liquidity."
        )
    elif history_elevated:
        alert_title = "24-hour volume above historical baseline"
        description = (
            "Current 24-hour volume is materially above the completed-day "
            "historical median."
        )
    else:
        alert_title = "High observed volume relative to available liquidity"
        description = (
            "Current 24-hour volume is high relative to aggregate token "
            "liquidity; historical confirmation may be unavailable."
        )

    return _alert_outcome(
        context,
        rule_id,
        version,
        title,
        severity,
        alert_title,
        description,
        {
            "volume_24h_usd": str(volume),
            "absolute_volume_context_usd": str(absolute_context),
            "absolute_volume_context_exceeded": volume >= absolute_context,
            "liquidity_usd": str(liquidity) if liquidity is not None else None,
            "volume_to_liquidity_ratio": str(ratio)
            if ratio is not None
            else None,
            "volume_to_liquidity_warning_ratio": str(warning_ratio),
            "volume_to_liquidity_critical_ratio": str(critical_ratio),
            "historical_baseline_usd": (
                str(baseline.baseline_volume_24h_usd)
                if history_complete
                and baseline is not None
                and baseline.baseline_volume_24h_usd is not None
                else None
            ),
            "historical_pool_address": (
                baseline.pool_address if baseline is not None else None
            ),
            "historical_current_pool_volume_usd": (
                str(historical_current_volume)
                if historical_current_volume is not None
                else None
            ),
            "historical_observation_count": (
                baseline.observation_count if baseline is not None else None
            ),
            "historical_window_days": (
                baseline.window_days if baseline is not None else None
            ),
            "historical_deviation_multiple": str(deviation)
            if deviation is not None
            else None,
            "historical_deviation_threshold": str(deviation_threshold),
            "historical_evidence_fresh": (
                history_complete and not history_stale
            ),
            "triggered_conditions": triggered_conditions,
            "methodology": (
                "Median completed daily volume over the configured window, "
                "compared with the same recorded top pool's current 24h "
                "volume; token-wide current volume is separately compared "
                "with positive aggregate reserve."
            ),
        },
        [
            "Historical deviation and volume-to-liquidity turnover are contextual indicators, not proof of manipulation.",
            "Wallet-level trading, wash trading, and coordinated activity cannot be established from these aggregate metrics.",
        ],
        "CoinGecko Onchain DEX API",
        evidence_completeness,
    )


def evaluate_extensions(context: DetectionContext) -> RuleOutcome:
    rule_id, version, title = (
        "TOKEN_EXTENSION_REVIEW",
        "1.1.0",
        "Token extension review",
    )
    if context.mint is None:
        return _missing(rule_id, version, title, "Mint extension evidence is unavailable.")

    extensions = getattr(context.mint, "extensions", None)
    if extensions is None:
        return _insufficient(
            rule_id,
            version,
            title,
            "Mint extension information is incomplete.",
            "partial",
        )

    age = _evidence_age_seconds(context.observed_at, context.mint.inspected_at)
    if age is None:
        return _insufficient(
            rule_id,
            version,
            title,
            "Mint extension evidence freshness could not be established.",
            "partial",
        )
    if age > context.settings.solana_evidence_max_age_seconds:
        return _stale(
            rule_id,
            version,
            title,
            f"Mint extension evidence is {age} seconds old.",
        )

    matched = [
        extension.name
        for extension in extensions
        if extension.name in REVIEW_EXTENSIONS
    ]
    unknown = [
        extension.name
        for extension in extensions
        if extension.name.startswith("UnknownExtension(")
        or not getattr(extension, "decoded", True)
    ]
    completeness = "partial" if unknown else "complete"
    if not matched:
        if unknown:
            return _insufficient(
                rule_id,
                version,
                title,
                "One or more Token-2022 extensions could not be decoded.",
                "partial",
            )
        return _clear(rule_id, version, title, "No listed review extension is present.")

    severity = (
        "medium"
        if {"PermanentDelegate", "PermissionedBurn", "Pausable"} & set(matched)
        else "low"
    )
    return _alert_outcome(
        context,
        rule_id,
        version,
        title,
        severity,
        "Token extensions warrant review",
        "One or more documented Token-2022 extensions are active.",
        {"extensions": matched, "token_program": context.mint.account.token_program},
        [
            "Extension presence is contextual and does not establish malicious intent.",
            "Review extension parameters and operational behavior separately.",
        ],
        "Solana JSON-RPC mint account",
        completeness,
    )


def deduplicate_alerts(alerts: list[DetectionAlert]) -> tuple[list[DetectionAlert], int]:
    seen: set[tuple[str, str]] = set()
    unique: list[DetectionAlert] = []
    for alert in alerts:
        key = (alert.rule_id, alert.alert_id)
        if key in seen:
            continue
        seen.add(key)
        unique.append(alert)
    return unique, len(alerts) - len(unique)


def _authority_state_is_consistent(authority: Any) -> bool:
    status = getattr(authority, "status", None)
    address = getattr(authority, "address", None)
    if status == "present":
        return isinstance(address, str) and bool(address.strip())
    if status == "revoked":
        return address is None
    return False


def _evidence_age_seconds(
    observed_at: datetime,
    evidence_at: datetime | None,
) -> int | None:
    if not isinstance(evidence_at, datetime):
        return None
    if evidence_at.tzinfo is None:
        evidence_at = evidence_at.replace(tzinfo=timezone.utc)
    return max(int((observed_at - evidence_at).total_seconds()), 0)


def _market_completeness(market: TokenScanResponse) -> str:
    if getattr(market, "unavailable_fields", None):
        return "partial"
    if getattr(market, "top_pools", None) == []:
        return "partial"
    return "complete"


def _trading_insufficient_reason(
    *,
    baseline_observation_count: int | None,
    minimum_observations: int,
    liquidity_available: bool,
    absolute_volume: Decimal,
    absolute_threshold: Decimal,
) -> str:
    reasons: list[str] = []
    if baseline_observation_count is None:
        reasons.append("No historical volume baseline is available")
    elif baseline_observation_count < minimum_observations:
        reasons.append(
            f"Only {baseline_observation_count} completed daily observations "
            f"were available; {minimum_observations} are required"
        )
    if not liquidity_available:
        reasons.append("positive aggregate liquidity is unavailable")
    if absolute_volume >= absolute_threshold:
        reasons.append(
            "absolute volume exceeds the contextual threshold but is not "
            "used as an anomaly trigger by itself"
        )
    if not reasons:
        reasons.append(
            "historical deviation and turnover evidence were insufficient"
        )
    return "; ".join(reasons) + "."


def _market_age_seconds(context: DetectionContext) -> int | None:
    if context.market is None:
        return None
    fetched = context.market.fetched_at
    if fetched.tzinfo is None:
        fetched = fetched.replace(tzinfo=timezone.utc)
    return max(int((context.observed_at - fetched).total_seconds()), 0)


def _alert_outcome(
    context: DetectionContext,
    rule_id: str,
    version: str,
    rule_title: str,
    severity: str,
    title: str,
    description: str,
    facts: dict[str, Any],
    indicators: list[str],
    source: str,
    completeness: str,
) -> RuleOutcome:
    fingerprint_data = {
        "rule_id": rule_id,
        "version": version,
        "mint": context.mint_address,
        "network": context.network,
        "facts": facts,
    }
    digest = hashlib.sha256(
        json.dumps(fingerprint_data, sort_keys=True, default=str).encode()
    ).hexdigest()[:24]
    alert = DetectionAlert(
        alert_id=digest,
        rule_id=rule_id,
        rule_version=version,
        severity=severity,
        title=title,
        description=description,
        observed_facts=facts,
        contextual_indicators=indicators,
        evidence_source=source,
        evidence_completeness=completeness,
        mint_address=context.mint_address,
        network=context.network,
        observed_at=context.observed_at,
    )
    result = RuleResult(
        rule_id=rule_id,
        version=version,
        title=rule_title,
        status="alert",
        summary=title,
        evidence_completeness=completeness,
    )
    return RuleOutcome(result=result, alert=alert)


def _missing(
    rule_id: str,
    version: str,
    title: str,
    summary: str,
    completeness: str = "unavailable",
) -> RuleOutcome:
    return RuleOutcome(
        RuleResult(
            rule_id=rule_id,
            version=version,
            title=title,
            status="insufficient_data",
            summary=summary,
            evidence_completeness=completeness,
        )
    )


def _insufficient(
    rule_id: str,
    version: str,
    title: str,
    summary: str,
    completeness: str = "complete",
) -> RuleOutcome:
    return RuleOutcome(
        RuleResult(
            rule_id=rule_id,
            version=version,
            title=title,
            status="insufficient_data",
            summary=summary,
            evidence_completeness=completeness,
        )
    )


def _not_evaluated(
    rule_id: str,
    version: str,
    title: str,
    summary: str,
) -> RuleOutcome:
    return RuleOutcome(
        RuleResult(
            rule_id=rule_id,
            version=version,
            title=title,
            status="not_evaluated",
            summary=summary,
            evidence_completeness="unavailable",
        )
    )


def _stale(
    rule_id: str,
    version: str,
    title: str,
    summary: str,
    completeness: str = "complete",
) -> RuleOutcome:
    return RuleOutcome(
        RuleResult(
            rule_id=rule_id,
            version=version,
            title=title,
            status="stale",
            summary=summary,
            evidence_completeness=completeness,
        )
    )


def _clear(
    rule_id: str,
    version: str,
    title: str,
    summary: str,
    completeness: str = "complete",
) -> RuleOutcome:
    return RuleOutcome(
        RuleResult(
            rule_id=rule_id,
            version=version,
            title=title,
            status="clear",
            summary=summary,
            evidence_completeness=completeness,
        )
    )
