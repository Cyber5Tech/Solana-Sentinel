from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from typing import Any

import httpx

from api.schemas.watchtower import (
    PoolTransactionCounts,
    TokenIdentity,
    TokenLiquidity,
    TokenMarketData,
    TokenScanResponse,
    TokenScanSource,
    TokenTradingActivity,
    TradingVolumeBaseline,
    TopPoolSummary,
    UnavailableField,
)
from config import Settings

from .addresses import normalize_solana_mint_address
from .coingecko import SOLANA_NETWORK_ID, CoinGeckoOnchainClient
from .errors import InvalidCoinGeckoResponseError, WatchtowerError

AVAILABILITY_NOTE = (
    "Null fields were not supplied by CoinGecko in this response. CoinGecko "
    "only supplies a market cap when the token value is verified."
)


class TokenScanner:
    """Normalize CoinGecko Onchain token data into Watchtower observations."""

    def __init__(
        self,
        settings: Settings,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        self.settings = settings
        self.coingecko = CoinGeckoOnchainClient(settings, client=client)

    async def scan(self, mint_address: str) -> TokenScanResponse:
        normalized_address = normalize_solana_mint_address(mint_address)
        payload = await self.coingecko.fetch_solana_token(normalized_address)
        token_item = _mapping(payload.get("data"))
        attributes = _mapping(token_item.get("attributes"))
        returned_address = _required_string(attributes, "address")

        if returned_address != normalized_address:
            raise InvalidCoinGeckoResponseError(
                "CoinGecko returned data for a different token address."
            )

        unavailable_fields: list[UnavailableField] = []
        market = TokenMarketData(
            price_usd=_decimal_value(
                attributes,
                "price_usd",
                "market.price_usd",
                "CoinGecko did not provide a USD price.",
                unavailable_fields,
            ),
            fdv_usd=_decimal_value(
                attributes,
                "fdv_usd",
                "market.fdv_usd",
                "CoinGecko did not provide fully diluted valuation.",
                unavailable_fields,
            ),
            market_cap_usd=_decimal_value(
                attributes,
                "market_cap_usd",
                "market.market_cap_usd",
                "CoinGecko did not provide a verified market cap.",
                unavailable_fields,
            ),
            total_supply=_decimal_value(
                attributes,
                "total_supply",
                "market.total_supply",
                "CoinGecko did not provide raw total supply.",
                unavailable_fields,
            ),
            normalized_total_supply=_decimal_value(
                attributes,
                "normalized_total_supply",
                "market.normalized_total_supply",
                "CoinGecko did not provide normalized total supply.",
                unavailable_fields,
            ),
        )

        total_reserve_usd = _decimal_value(
            attributes,
            "total_reserve_in_usd",
            "liquidity.total_reserve_usd",
            "CoinGecko did not provide aggregate token liquidity.",
            unavailable_fields,
        )
        volume_usd = _mapping(attributes.get("volume_usd"))
        volume_24h_usd = _decimal_value(
            volume_usd,
            "h24",
            "trading_activity.volume_24h_usd",
            "CoinGecko did not provide 24-hour trading volume.",
            unavailable_fields,
        )
        last_trade_at = _unix_timestamp(attributes.get("last_trade_timestamp"))

        if last_trade_at is None:
            unavailable_fields.append(
                UnavailableField(
                    field="trading_activity.last_trade_at",
                    reason="CoinGecko did not provide the latest trade timestamp.",
                )
            )

        included = payload.get("included")
        pools = (
            [
                _normalize_pool(item, normalized_address)
                for item in included
                if isinstance(item, dict)
            ]
            if isinstance(included, list)
            else []
        )

        if not pools:
            unavailable_fields.append(
                UnavailableField(
                    field="top_pools",
                    reason="CoinGecko did not include top-pool data for this token.",
                )
            )

        fetched_at = datetime.now(timezone.utc)
        volume_baseline = None
        if self.settings.trading_history_enabled:
            if not pools:
                unavailable_fields.append(
                    UnavailableField(
                        field="trading_activity.volume_baseline",
                        reason=(
                            "A top pool is required for historical volume "
                            "comparison."
                        ),
                    )
                )
            else:
                baseline_pool = pools[0]
                try:
                    history_payload = (
                        await self.coingecko.fetch_solana_pool_ohlcv(
                            baseline_pool.address,
                            before_timestamp=int(fetched_at.timestamp()),
                        )
                    )
                    volume_baseline = _normalize_volume_baseline(
                        history_payload,
                        pool_address=baseline_pool.address,
                        fetched_at=fetched_at,
                        requested_days=(
                            self.settings.trading_history_window_days
                        ),
                        minimum_observations=(
                            self.settings.trading_history_min_observations
                        ),
                    )
                    if (
                        volume_baseline.observation_count
                        < self.settings.trading_history_min_observations
                    ):
                        unavailable_fields.append(
                            UnavailableField(
                                field="trading_activity.volume_baseline",
                                reason=(
                                    "CoinGecko returned fewer than the "
                                    "required completed daily observations "
                                    "for a robust historical baseline."
                                ),
                            )
                        )
                except WatchtowerError as error:
                    unavailable_fields.append(
                        UnavailableField(
                            field="trading_activity.volume_baseline",
                            reason=(
                                "CoinGecko historical pool volume is "
                                f"unavailable ({error.code})."
                            ),
                        )
                    )

        return TokenScanResponse(
            mint_address=normalized_address,
            token=TokenIdentity(
                address=returned_address,
                name=_required_string(attributes, "name"),
                symbol=_required_string(attributes, "symbol"),
                decimals=_required_int(attributes, "decimals"),
                image_url=_optional_string(attributes.get("image_url")),
                coingecko_coin_id=_optional_string(
                    attributes.get("coingecko_coin_id")
                ),
            ),
            market=market,
            liquidity=TokenLiquidity(total_reserve_usd=total_reserve_usd),
            trading_activity=TokenTradingActivity(
                volume_24h_usd=volume_24h_usd,
                last_trade_at=last_trade_at,
                volume_baseline=volume_baseline,
            ),
            top_pools=pools,
            unavailable_fields=unavailable_fields,
            availability_note=AVAILABILITY_NOTE,
            source=TokenScanSource(
                endpoint=(
                    f"/onchain/networks/{SOLANA_NETWORK_ID}"
                    f"/tokens/{normalized_address}"
                ),
            ),
            fetched_at=fetched_at,
        )


def _normalize_pool(item: dict[str, Any], requested_address: str) -> TopPoolSummary:
    attributes = _mapping(item.get("attributes"))
    relationships = _mapping(item.get("relationships"))
    base_token_id = _relationship_id(relationships, "base_token")
    quote_token_id = _relationship_id(relationships, "quote_token")
    dex_id = _relationship_id(relationships, "dex")
    transactions = _mapping(attributes.get("transactions"))
    transactions_24h = _mapping(transactions.get("h24"))
    price_changes = _mapping(attributes.get("price_change_percentage"))
    volume_usd = _mapping(attributes.get("volume_usd"))

    requested_token_side = None
    if base_token_id is not None and quote_token_id is not None:
        if _mint_from_reference(base_token_id) == requested_address:
            requested_token_side = "base"
        elif _mint_from_reference(quote_token_id) == requested_address:
            requested_token_side = "quote"

    return TopPoolSummary(
        address=_required_string(attributes, "address"),
        name=_optional_string(attributes.get("name")),
        dex_id=dex_id,
        requested_token_side=requested_token_side,
        base_token_id=base_token_id,
        quote_token_id=quote_token_id,
        base_token_price_usd=_optional_decimal(attributes.get("base_token_price_usd")),
        quote_token_price_usd=_optional_decimal(
            attributes.get("quote_token_price_usd")
        ),
        base_token_balance=_optional_decimal(attributes.get("base_token_balance")),
        quote_token_balance=_optional_decimal(attributes.get("quote_token_balance")),
        base_token_liquidity_usd=_optional_decimal(
            attributes.get("base_token_liquidity_usd")
        ),
        quote_token_liquidity_usd=_optional_decimal(
            attributes.get("quote_token_liquidity_usd")
        ),
        reserve_in_usd=_optional_decimal(attributes.get("reserve_in_usd")),
        volume_24h_usd=_optional_decimal(volume_usd.get("h24")),
        price_change_24h_percentage=_optional_decimal(price_changes.get("h24")),
        transactions_24h=PoolTransactionCounts(
            buys=_optional_int(transactions_24h.get("buys")),
            sells=_optional_int(transactions_24h.get("sells")),
            buyers=_optional_int(transactions_24h.get("buyers")),
            sellers=_optional_int(transactions_24h.get("sellers")),
            unique_traders=_optional_int(transactions_24h.get("unique_traders")),
        ),
        created_at=_iso_timestamp(attributes.get("pool_created_at")),
        last_trade_at=_unix_timestamp(attributes.get("last_trade_timestamp")),
    )


def _normalize_volume_baseline(
    payload: dict[str, Any],
    *,
    pool_address: str,
    fetched_at: datetime,
    requested_days: int,
    minimum_observations: int,
) -> TradingVolumeBaseline:
    data = _mapping(payload.get("data"))
    attributes = _mapping(data.get("attributes"))
    raw_rows = attributes.get("ohlcv_list")

    if not isinstance(raw_rows, list):
        raise InvalidCoinGeckoResponseError(
            "CoinGecko returned an invalid OHLCV response shape."
        )

    completed_by_timestamp: dict[int, Decimal] = {}
    for row in raw_rows:
        if not isinstance(row, list) or len(row) < 6:
            continue

        timestamp = _optional_int(row[0])
        volume = _optional_decimal(row[5])
        if timestamp is None or volume is None or volume < 0:
            continue

        try:
            observed_at = datetime.fromtimestamp(timestamp, tz=timezone.utc)
        except (OverflowError, OSError, ValueError):
            continue
        if observed_at.date() >= fetched_at.date():
            continue
        completed_by_timestamp[timestamp] = volume

    ordered = sorted(completed_by_timestamp.items())
    selected = ordered[-requested_days:]
    volumes = sorted(volume for _, volume in selected)
    baseline = (
        _median_decimal(volumes)
        if len(volumes) >= minimum_observations
        else None
    )
    if baseline is not None and baseline <= 0:
        baseline = None

    latest_observation_at = (
        datetime.fromtimestamp(selected[-1][0], tz=timezone.utc)
        if selected
        else None
    )
    return TradingVolumeBaseline(
        pool_address=pool_address,
        window_days=requested_days,
        requested_days=requested_days,
        observation_count=len(selected),
        baseline_volume_24h_usd=baseline,
        latest_observation_at=latest_observation_at,
        fetched_at=fetched_at,
    )


def _median_decimal(values: list[Decimal]) -> Decimal:
    middle = len(values) // 2
    if len(values) % 2:
        return values[middle]
    return (values[middle - 1] + values[middle]) / Decimal(2)


def _mapping(value: Any) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def _optional_string(value: Any) -> str | None:
    return value if isinstance(value, str) and value else None


def _required_string(data: dict[str, Any], field: str) -> str:
    value = _optional_string(data.get(field))

    if value is None:
        raise InvalidCoinGeckoResponseError(
            f"CoinGecko response is missing required field '{field}'."
        )

    return value


def _required_int(data: dict[str, Any], field: str) -> int:
    value = data.get(field)

    if isinstance(value, bool) or not isinstance(value, int):
        raise InvalidCoinGeckoResponseError(
            f"CoinGecko response has an invalid '{field}' value."
        )

    return value


def _optional_int(value: Any) -> int | None:
    if isinstance(value, bool):
        return None

    if isinstance(value, int):
        return value

    if isinstance(value, str):
        try:
            return int(value)
        except ValueError:
            return None

    return None


def _optional_decimal(value: Any) -> Decimal | None:
    if value is None or isinstance(value, bool):
        return None

    try:
        return Decimal(str(value))
    except (InvalidOperation, ValueError):
        return None


def _decimal_value(
    data: dict[str, Any],
    source_field: str,
    response_field: str,
    unavailable_reason: str,
    unavailable_fields: list[UnavailableField],
) -> Decimal | None:
    value = _optional_decimal(data.get(source_field))

    if value is None:
        unavailable_fields.append(
            UnavailableField(
                field=response_field,
                reason=unavailable_reason,
            )
        )

    return value


def _unix_timestamp(value: Any) -> datetime | None:
    seconds = _optional_int(value)

    if seconds is None:
        return None

    try:
        return datetime.fromtimestamp(seconds, tz=timezone.utc)
    except (OverflowError, OSError, ValueError):
        return None


def _iso_timestamp(value: Any) -> datetime | None:
    if not isinstance(value, str) or not value:
        return None

    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None

    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=timezone.utc)

    return parsed.astimezone(timezone.utc)


def _relationship_id(
    relationships: dict[str, Any],
    relationship_name: str,
) -> str | None:
    relationship = _mapping(relationships.get(relationship_name))
    data = _mapping(relationship.get("data"))
    return _optional_string(data.get("id"))


def _mint_from_reference(reference: str | None) -> str | None:
    if reference is None:
        return None

    prefix = f"{SOLANA_NETWORK_ID}_"
    return reference.removeprefix(prefix)
