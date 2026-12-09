import json
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace
from unittest import TestCase

from detection.rules import (
    DetectionContext,
    deduplicate_alerts,
    evaluate_extensions,
    evaluate_freeze_authority,
    evaluate_holder_concentration,
    evaluate_liquidity_risk,
    evaluate_mint_authority,
    evaluate_rules,
    evaluate_trading_anomaly,
)

MINT = "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v"
NOW = datetime.now(timezone.utc)


def settings(network="mainnet-beta") -> SimpleNamespace:
    return SimpleNamespace(
        solana_network=network,
        holder_concentration_warning_percent=20,
        holder_concentration_critical_percent=50,
        liquidity_warning_usd=100_000,
        liquidity_critical_usd=10_000,
        market_data_max_age_seconds=3600,
        solana_evidence_max_age_seconds=300,
        trading_volume_threshold_usd=5_000_000,
        trading_history_min_observations=5,
        trading_history_window_days=7,
        trading_history_max_age_seconds=172_800,
        trading_volume_deviation_multiplier=3,
        trading_volume_to_liquidity_warning_ratio=5,
        trading_volume_to_liquidity_critical_ratio=10,
    )


def mint(
    *,
    mint_status="revoked",
    freeze_status="revoked",
    extensions=None,
    inspected_at=NOW,
) -> SimpleNamespace:
    return SimpleNamespace(
        mint_authority=SimpleNamespace(
            status=mint_status,
            address="Authority111" if mint_status == "present" else None,
        ),
        freeze_authority=SimpleNamespace(
            status=freeze_status,
            address="Freeze111" if freeze_status == "present" else None,
        ),
        account=SimpleNamespace(token_program="token-2022"),
        extensions=extensions or [],
        inspected_at=inspected_at,
    )


def holders(
    *,
    share="65",
    supply_status="available",
    observed_at=NOW,
    owner_resolved=True,
    owners=None,
) -> SimpleNamespace:
    return SimpleNamespace(
        supply_status=supply_status,
        owners=(
            owners
            if owners is not None
            else [
                SimpleNamespace(
                    owner_resolved=owner_resolved,
                    owner_address="Owner111" if owner_resolved else None,
                    percentage_of_verified_supply=(
                        Decimal(share) if owner_resolved else None
                    ),
                    balance_ui="650",
                    token_account_count=2,
                )
            ]
        ),
        observed_at=observed_at,
    )


def market(
    *,
    reserve="5000",
    volume="6000000",
    age_seconds=60,
    unavailable_fields=None,
    top_pools=None,
    baseline_volume=None,
    baseline_observations=None,
    baseline_age_seconds=60,
    baseline_latest_age_seconds=86_400,
    baseline_fetched_at=None,
    baseline_pool_volume=None,
) -> SimpleNamespace:
    volume_baseline = None
    pool_address = "Pool111"
    if baseline_volume is not None or baseline_observations is not None:
        volume_baseline = SimpleNamespace(
            pool_address=pool_address,
            window_days=7,
            requested_days=7,
            observation_count=(
                baseline_observations
                if baseline_observations is not None
                else 7
            ),
            baseline_volume_24h_usd=(
                Decimal(baseline_volume)
                if baseline_volume is not None
                else None
            ),
            fetched_at=(
                baseline_fetched_at
                if baseline_fetched_at is not None
                else NOW - timedelta(seconds=baseline_age_seconds)
            ),
            latest_observation_at=(
                NOW - timedelta(seconds=baseline_latest_age_seconds)
            ),
        )
    if top_pools is None:
        top_pools = [
            SimpleNamespace(
                address=pool_address,
                volume_24h_usd=(
                    Decimal(baseline_pool_volume)
                    if baseline_pool_volume is not None
                    else Decimal(volume)
                    if volume is not None
                    else None
                ),
            )
        ]
    return SimpleNamespace(
        liquidity=SimpleNamespace(
            total_reserve_usd=(
                Decimal(reserve) if reserve is not None else None
            )
        ),
        trading_activity=SimpleNamespace(
            volume_24h_usd=(
                Decimal(volume) if volume is not None else None
            ),
            volume_baseline=volume_baseline,
        ),
        fetched_at=NOW - timedelta(seconds=age_seconds),
        unavailable_fields=unavailable_fields or [],
        top_pools=top_pools,
    )


def context(**overrides) -> DetectionContext:
    values = {
        "settings": settings(),
        "mint_address": MINT,
        "network": "mainnet-beta",
        "rpc_host": "solana-mainnet.g.alchemy.com",
        "observed_at": NOW,
        "mint": mint(),
        "holders": holders(),
        "market": market(),
    }
    values.update(overrides)
    return DetectionContext(**values)


class DetectionRuleTests(TestCase):
    def test_all_rule_definitions_use_corrected_version(self) -> None:
        outcomes = evaluate_rules(context())

        self.assertEqual(
            {
                outcome.result.rule_id: outcome.result.version
                for outcome in outcomes
            },
            {
                "ACTIVE_MINT_AUTHORITY": "1.1.0",
                "ACTIVE_FREEZE_AUTHORITY": "1.1.0",
                "HOLDER_CONCENTRATION": "1.1.0",
                "LIQUIDITY_RISK": "1.1.0",
                "TRADING_ANOMALY": "1.2.0",
                "TOKEN_EXTENSION_REVIEW": "1.1.0",
            },
        )
        self.assertEqual(len(outcomes), 6)

    def test_active_authorities_alert_but_revoked_authorities_clear(self) -> None:
        active = evaluate_mint_authority(
            context(mint=mint(mint_status="present"))
        )
        self.assertEqual(active.result.status, "alert")
        self.assertEqual(active.alert.severity, "medium")
        self.assertEqual(
            active.alert.verdict,
            "no_automatic_verdict",
        )

        freeze = evaluate_freeze_authority(
            context(mint=mint(freeze_status="present"))
        )
        self.assertEqual(freeze.result.status, "alert")
        self.assertEqual(
            evaluate_mint_authority(context()).result.status,
            "clear",
        )
        self.assertEqual(
            evaluate_freeze_authority(context()).result.status,
            "clear",
        )

    def test_holder_concentration_is_explicitly_partial(self) -> None:
        outcome = evaluate_holder_concentration(context())
        self.assertEqual(outcome.result.status, "alert")
        self.assertEqual(outcome.result.evidence_completeness, "partial")
        self.assertFalse(
            outcome.alert.observed_facts["dataset_is_comprehensive"]
        )
        self.assertTrue(
            any("not a complete holder census" in item for item in outcome.alert.contextual_indicators)
        )

    def test_concentration_insufficient_without_valid_supply(self) -> None:
        outcome = evaluate_holder_concentration(
            context(holders=holders(supply_status="native-mint"))
        )
        self.assertEqual(outcome.result.status, "insufficient_data")
        self.assertIsNone(outcome.alert)

    def test_liquidity_rules_handle_low_and_stale_data(self) -> None:
        low = evaluate_liquidity_risk(context(market=market(reserve="5000")))
        self.assertEqual(low.result.status, "alert")
        self.assertIn(
            "withdrawal is not inferred",
            " ".join(low.alert.contextual_indicators),
        )

        stale = evaluate_liquidity_risk(
            context(market=market(age_seconds=7200))
        )
        self.assertEqual(stale.result.status, "stale")
        self.assertIsNone(stale.alert)

    def test_high_volume_alone_does_not_trigger_anomaly(self) -> None:
        outcome = evaluate_trading_anomaly(
            context(
                market=market(
                    reserve="100000000",
                    volume="6000000",
                )
            )
        )

        self.assertEqual(outcome.result.status, "insufficient_data")
        self.assertIsNone(outcome.alert)
        self.assertIn("contextual threshold", outcome.result.summary)

    def test_phase82_tokens_no_longer_alert_on_volume_alone(self) -> None:
        fixture_path = (
            Path(__file__).resolve().parent
            / "fixtures"
            / "trading_anomaly_phase82.json"
        )
        fixture = json.loads(fixture_path.read_text(encoding="utf-8"))

        for item in fixture["tokens"]:
            with self.subTest(token=item["name"]):
                outcome = evaluate_trading_anomaly(
                    context(
                        market=market(
                            reserve=item["liquidity_usd"],
                            volume=item["volume_24h_usd"],
                        )
                    )
                )
                self.assertEqual(item["old_rule"]["status"], "alert")
                self.assertEqual(item["old_rule"]["version"], "1.1.0")
                self.assertEqual(
                    outcome.result.status,
                    "insufficient_data",
                )
                self.assertEqual(outcome.result.version, "1.2.0")
                self.assertIsNone(outcome.alert)

    def test_market_rules_are_not_evaluated_on_network_mismatch(self) -> None:
        devnet = context(network="devnet", settings=settings("devnet"))
        self.assertEqual(
            evaluate_liquidity_risk(devnet).result.status,
            "not_evaluated",
        )
        self.assertEqual(
            evaluate_trading_anomaly(devnet).result.status,
            "not_evaluated",
        )

    def test_extension_review_is_contextual(self) -> None:
        extensions = [
            SimpleNamespace(name="PermanentDelegate"),
            SimpleNamespace(name="TransferFeeConfig"),
        ]
        outcome = evaluate_extensions(
            context(mint=mint(extensions=extensions))
        )
        self.assertEqual(outcome.result.status, "alert")
        self.assertEqual(outcome.alert.severity, "medium")
        self.assertEqual(
            outcome.alert.observed_facts["extensions"],
            ["PermanentDelegate", "TransferFeeConfig"],
        )

    def test_missing_evidence_is_insufficient_not_clear(self) -> None:
        outcome = evaluate_liquidity_risk(context(market=None))
        self.assertEqual(outcome.result.status, "insufficient_data")
        self.assertIsNone(outcome.alert)

    def test_unknown_or_incomplete_authorities_are_insufficient(
        self,
    ) -> None:
        cases = (
            SimpleNamespace(status="unknown", address=None),
            SimpleNamespace(status="present", address=None),
            SimpleNamespace(status="revoked", address="Unexpected111"),
        )
        for authority in cases:
            mint_value = mint()
            mint_value.mint_authority = authority
            mint_value.freeze_authority = authority
            with self.subTest(authority=authority):
                mint_outcome = evaluate_mint_authority(
                    context(mint=mint_value)
                )
                freeze_outcome = evaluate_freeze_authority(
                    context(mint=mint_value)
                )
                self.assertEqual(
                    mint_outcome.result.status,
                    "insufficient_data",
                )
                self.assertEqual(
                    freeze_outcome.result.status,
                    "insufficient_data",
                )
                self.assertIsNone(mint_outcome.alert)
                self.assertIsNone(freeze_outcome.alert)
                self.assertEqual(
                    mint_outcome.result.evidence_completeness,
                    "partial",
                )

    def test_stale_mint_evidence_is_stale_for_authority_and_extensions(
        self,
    ) -> None:
        mint_value = mint(inspected_at=NOW - timedelta(seconds=301))
        mint_value.mint_authority = SimpleNamespace(
            status="present",
            address="Authority111",
        )
        mint_value.freeze_authority = SimpleNamespace(
            status="present",
            address="Freeze111",
        )
        mint_value.extensions = [
            SimpleNamespace(name="PermanentDelegate", decoded=True)
        ]

        for outcome in (
            evaluate_mint_authority(context(mint=mint_value)),
            evaluate_freeze_authority(context(mint=mint_value)),
            evaluate_extensions(context(mint=mint_value)),
        ):
            self.assertEqual(outcome.result.status, "stale")
            self.assertIsNone(outcome.alert)

    def test_mint_evidence_at_freshness_boundary_is_current(self) -> None:
        mint_value = mint(inspected_at=NOW - timedelta(seconds=300))
        mint_value.mint_authority = SimpleNamespace(
            status="present",
            address="Authority111",
        )

        outcome = evaluate_mint_authority(context(mint=mint_value))

        self.assertEqual(outcome.result.status, "alert")

    def test_holder_thresholds_and_boundaries(self) -> None:
        cases = (
            ("19.999", "clear", None),
            ("20", "alert", "medium"),
            ("49.999", "alert", "medium"),
            ("50", "alert", "high"),
            ("65", "alert", "high"),
        )
        for share, status, severity in cases:
            with self.subTest(share=share):
                outcome = evaluate_holder_concentration(
                    context(holders=holders(share=share))
                )
                self.assertEqual(outcome.result.status, status)
                if severity is None:
                    self.assertIsNone(outcome.alert)
                else:
                    self.assertEqual(outcome.alert.severity, severity)
                self.assertEqual(
                    outcome.result.evidence_completeness,
                    "partial",
                )

    def test_holder_missing_partial_and_stale_data(self) -> None:
        missing = evaluate_holder_concentration(context(holders=None))
        unresolved = evaluate_holder_concentration(
            context(holders=holders(owner_resolved=False))
        )
        stale = evaluate_holder_concentration(
            context(
                holders=holders(
                    observed_at=NOW - timedelta(seconds=301)
                )
            )
        )
        boundary = evaluate_holder_concentration(
            context(
                holders=holders(
                    observed_at=NOW - timedelta(seconds=300)
                )
            )
        )

        self.assertEqual(missing.result.status, "insufficient_data")
        self.assertEqual(unresolved.result.status, "insufficient_data")
        self.assertEqual(
            unresolved.result.evidence_completeness,
            "partial",
        )
        self.assertEqual(stale.result.status, "stale")
        self.assertIsNone(stale.alert)
        self.assertEqual(boundary.result.status, "alert")

    def test_liquidity_thresholds_boundaries_and_partial_coverage(
        self,
    ) -> None:
        cases = (
            ("9999.99", "alert", "high"),
            ("10000", "alert", "high"),
            ("10000.01", "alert", "medium"),
            ("100000", "alert", "medium"),
            ("100000.01", "clear", None),
        )
        for reserve, status, severity in cases:
            with self.subTest(reserve=reserve):
                outcome = evaluate_liquidity_risk(
                    context(market=market(reserve=reserve))
                )
                self.assertEqual(outcome.result.status, status)
                if severity is None:
                    self.assertIsNone(outcome.alert)
                else:
                    self.assertEqual(outcome.alert.severity, severity)

        partial = evaluate_liquidity_risk(
            context(
                market=market(
                    reserve="5000",
                    unavailable_fields=["top_pools"],
                    top_pools=[],
                )
            )
        )
        self.assertEqual(partial.result.status, "alert")
        self.assertEqual(
            partial.result.evidence_completeness,
            "partial",
        )

    def test_liquidity_missing_and_stale_data(self) -> None:
        missing_reserve = evaluate_liquidity_risk(
            context(market=market(reserve=None))
        )
        stale = evaluate_liquidity_risk(
            context(market=market(age_seconds=3601))
        )
        boundary = evaluate_liquidity_risk(
            context(market=market(age_seconds=3600))
        )

        self.assertEqual(
            missing_reserve.result.status,
            "insufficient_data",
        )
        self.assertEqual(
            missing_reserve.result.evidence_completeness,
            "partial",
        )
        self.assertEqual(stale.result.status, "stale")
        self.assertEqual(boundary.result.status, "alert")

    def test_high_volume_with_ordinary_history_is_clear(self) -> None:
        outcome = evaluate_trading_anomaly(
            context(
                market=market(
                    reserve="100000000",
                    volume="6000000",
                    baseline_volume="5000000",
                )
            )
        )

        self.assertEqual(outcome.result.status, "clear")
        self.assertIsNone(outcome.alert)
        self.assertEqual(outcome.result.version, "1.2.0")
        self.assertNotEqual(outcome.result.version, "1.1.0")

    def test_historical_deviation_is_a_medium_signal(self) -> None:
        outcome = evaluate_trading_anomaly(
            context(
                market=market(
                    reserve="100000000",
                    volume="4000000",
                    baseline_volume="1000000",
                )
            )
        )

        self.assertEqual(outcome.result.status, "alert")
        self.assertEqual(outcome.alert.severity, "medium")
        self.assertEqual(
            outcome.alert.observed_facts["triggered_conditions"],
            ["historical_volume_deviation"],
        )
        self.assertEqual(
            outcome.alert.observed_facts["historical_observation_count"],
            7,
        )
        self.assertEqual(
            outcome.alert.observed_facts["historical_deviation_multiple"],
            "4",
        )
        self.assertEqual(
            outcome.alert.observed_facts["historical_current_pool_volume_usd"],
            "4000000",
        )
        self.assertIn(
            "same recorded top pool's current 24h volume",
            outcome.alert.observed_facts["methodology"],
        )
        self.assertFalse(
            outcome.alert.observed_facts["absolute_volume_context_exceeded"]
        )

    def test_historical_deviation_does_not_use_token_wide_volume(self) -> None:
        outcome = evaluate_trading_anomaly(
            context(
                market=market(
                    reserve="100000000",
                    volume="50000000",
                    baseline_volume="1000000",
                    baseline_pool_volume="1000000",
                )
            )
        )

        self.assertEqual(outcome.result.status, "clear")
        self.assertIsNone(outcome.alert)

    def test_volume_to_liquidity_boundaries_and_severity(self) -> None:
        cases = (
            ("4999999.99", "1000000", "clear", None),
            ("5000000", "1000000", "alert", "low"),
            ("9999999.99", "1000000", "alert", "low"),
            ("10000000", "1000000", "alert", "medium"),
        )
        for volume, liquidity, status, severity in cases:
            with self.subTest(volume=volume, liquidity=liquidity):
                outcome = evaluate_trading_anomaly(
                    context(
                        market=market(
                            reserve=liquidity,
                            volume=volume,
                            baseline_volume=volume,
                        )
                    )
                )
                self.assertEqual(outcome.result.status, status)
                if severity is None:
                    self.assertIsNone(outcome.alert)
                else:
                    self.assertEqual(outcome.alert.severity, severity)
                    self.assertIn(
                        "volume_to_liquidity_turnover",
                        outcome.alert.observed_facts[
                            "triggered_conditions"
                        ],
                    )

    def test_combined_signals_are_required_for_high_severity(self) -> None:
        outcome = evaluate_trading_anomaly(
            context(
                market=market(
                    reserve="1000000",
                    volume="30000000",
                    baseline_volume="5000000",
                )
            )
        )

        self.assertEqual(outcome.result.status, "alert")
        self.assertEqual(outcome.alert.severity, "high")
        self.assertEqual(
            set(outcome.alert.observed_facts["triggered_conditions"]),
            {
                "historical_volume_deviation",
                "volume_to_liquidity_turnover",
            },
        )

    def test_trading_missing_and_insufficient_history_are_safe(self) -> None:
        no_history = evaluate_trading_anomaly(
            context(market=market(reserve="10000000", volume="5000000"))
        )
        insufficient_history = evaluate_trading_anomaly(
            context(
                market=market(
                    reserve="10000000",
                    volume="5000000",
                    baseline_volume="5000000",
                    baseline_observations=4,
                )
            )
        )
        missing_volume = evaluate_trading_anomaly(
            context(market=market(volume=None))
        )

        for outcome in (
            no_history,
            insufficient_history,
            missing_volume,
        ):
            self.assertEqual(outcome.result.status, "insufficient_data")
            self.assertIsNone(outcome.alert)
            self.assertEqual(
                outcome.result.evidence_completeness,
                "partial",
            )
        self.assertIn("4 completed daily observations", insufficient_history.result.summary)

    def test_trading_missing_and_zero_liquidity_are_safe(self) -> None:
        for reserve in (None, "0"):
            with self.subTest(reserve=reserve):
                outcome = evaluate_trading_anomaly(
                    context(
                        market=market(
                            reserve=reserve,
                            volume="6000000",
                            baseline_volume="5000000",
                        )
                    )
                )
                self.assertEqual(
                    outcome.result.status,
                    "insufficient_data",
                )
                self.assertIsNone(outcome.alert)
                self.assertIn(
                    "positive aggregate liquidity",
                    outcome.result.summary,
                )

    def test_trading_stale_current_and_historical_data(self) -> None:
        stale_current = evaluate_trading_anomaly(
            context(
                market=market(
                    age_seconds=3601,
                    reserve="10000000",
                    volume="5000000",
                    baseline_volume="5000000",
                )
            )
        )
        stale_history = evaluate_trading_anomaly(
            context(
                market=market(
                    reserve="10000000",
                    volume="5000000",
                    baseline_volume="5000000",
                    baseline_age_seconds=3601,
                )
            )
        )
        stale_observations = evaluate_trading_anomaly(
            context(
                market=market(
                    reserve="10000000",
                    volume="5000000",
                    baseline_volume="5000000",
                    baseline_latest_age_seconds=172_801,
                )
            )
        )

        self.assertEqual(stale_current.result.status, "stale")
        self.assertEqual(stale_history.result.status, "stale")
        self.assertEqual(stale_observations.result.status, "stale")
        self.assertIsNone(stale_history.alert)
        self.assertIsNone(stale_observations.alert)

    def test_trading_partial_evidence_is_not_complete(self) -> None:
        outcome = evaluate_trading_anomaly(
            context(
                market=market(
                    reserve="100000000",
                    volume="6000000",
                    baseline_volume="5000000",
                    unavailable_fields=[
                        "trading_activity.last_trade_at"
                    ],
                )
            )
        )

        self.assertEqual(outcome.result.status, "clear")
        self.assertEqual(
            outcome.result.evidence_completeness,
            "partial",
        )

    def test_trading_alert_avoids_manipulation_conclusions(self) -> None:
        outcome = evaluate_trading_anomaly(
            context(
                market=market(
                    reserve="1000000",
                    volume="30000000",
                    baseline_volume="5000000",
                )
            )
        )

        indicators = " ".join(outcome.alert.contextual_indicators)
        self.assertIn("not proof of manipulation", indicators)
        self.assertIn("cannot be established", indicators)
        self.assertNotIn("wash trading detected", indicators.lower())

    def test_extension_review_known_unknown_and_missing(self) -> None:
        no_extensions = evaluate_extensions(
            context(mint=mint(extensions=[]))
        )
        low = evaluate_extensions(
            context(
                mint=mint(
                    extensions=[
                        SimpleNamespace(
                            name="TransferFeeConfig",
                            decoded=True,
                        )
                    ]
                )
            )
        )
        unknown = evaluate_extensions(
            context(
                mint=mint(
                    extensions=[
                        SimpleNamespace(
                            name="UnknownExtension(99)",
                            decoded=False,
                        )
                    ]
                )
            )
        )
        mixed = evaluate_extensions(
            context(
                mint=mint(
                    extensions=[
                        SimpleNamespace(
                            name="PermanentDelegate",
                            decoded=True,
                        ),
                        SimpleNamespace(
                            name="UnknownExtension(99)",
                            decoded=False,
                        ),
                    ]
                )
            )
        )
        missing = evaluate_extensions(context(mint=None))

        self.assertEqual(no_extensions.result.status, "clear")
        self.assertEqual(low.result.status, "alert")
        self.assertEqual(low.alert.severity, "low")
        self.assertEqual(unknown.result.status, "insufficient_data")
        self.assertEqual(unknown.result.evidence_completeness, "partial")
        self.assertEqual(mixed.result.status, "alert")
        self.assertEqual(mixed.alert.severity, "medium")
        self.assertEqual(mixed.result.evidence_completeness, "partial")
        self.assertEqual(missing.result.status, "insufficient_data")

    def test_alert_provenance_and_network_are_preserved(self) -> None:
        outcome = evaluate_mint_authority(
            context(mint=mint(mint_status="present"))
        )
        alert = outcome.alert

        self.assertIsNotNone(alert)
        self.assertEqual(alert.evidence_source, "Solana JSON-RPC mint account")
        self.assertEqual(alert.observed_at, NOW)
        self.assertEqual(alert.network, "mainnet-beta")
        self.assertEqual(alert.mint_address, MINT)
        self.assertEqual(alert.evidence_completeness, "complete")
        self.assertEqual(alert.verdict, "no_automatic_verdict")
        self.assertTrue(alert.alert_id)

    def test_rule_outcomes_remain_distinct(self) -> None:
        statuses = {
            evaluate_mint_authority(
                context(mint=mint(mint_status="present"))
            ).result.status,
            evaluate_mint_authority(context()).result.status,
            evaluate_mint_authority(context(mint=None)).result.status,
            evaluate_liquidity_risk(
                context(network="devnet", settings=settings("devnet"))
            ).result.status,
            evaluate_liquidity_risk(
                context(market=market(age_seconds=3601))
            ).result.status,
        }
        self.assertEqual(
            statuses,
            {
                "alert",
                "clear",
                "insufficient_data",
                "not_evaluated",
                "stale",
            },
        )

    def test_duplicate_alerts_are_suppressed_by_rule_and_fingerprint(self) -> None:
        alert = evaluate_holder_concentration(context()).alert
        unique, duplicate_count = deduplicate_alerts([alert, alert])
        self.assertEqual(len(unique), 1)
        self.assertEqual(duplicate_count, 1)
