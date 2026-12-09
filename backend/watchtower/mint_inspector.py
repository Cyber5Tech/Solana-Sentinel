import base64
import binascii
import struct
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any
from urllib.parse import urlsplit

import httpx

from api.schemas.mint_inspection import (
    AuthorityState,
    InspectedAccount,
    MintExtensionInfo,
    MintInspectionResponse,
    MintInspectionSource,
)
from config import Settings

from .addresses import encode_base58, normalize_solana_mint_address
from .errors import (
    InvalidMintAccountError,
    SolanaAccountNotFoundError,
    SolanaRpcUpstreamError,
    UnsupportedMintAccountError,
    WatchtowerConfigurationError,
)
from .solana_rpc import post_solana_rpc

SPL_TOKEN_PROGRAM_ID = "TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA"
TOKEN_2022_PROGRAM_ID = "TokenzQdBNbLqP5VEhdkAS6EPFLC1PHnBqCXEpPxuEb"
MINT_BASE_LENGTH = 82
NATIVE_MINT_ADDRESS = "So11111111111111111111111111111111111111112"
TOKEN_2022_ACCOUNT_TYPE_OFFSET = 165
TOKEN_2022_EXTENSION_OFFSET = 166
ACCOUNT_TYPE_MINT = 1

EXTENSION_NAMES = {
    0: "Uninitialized",
    1: "TransferFeeConfig",
    2: "TransferFeeAmount",
    3: "MintCloseAuthority",
    4: "ConfidentialTransferMint",
    5: "ConfidentialTransferAccount",
    6: "DefaultAccountState",
    7: "ImmutableOwner",
    8: "MemoTransfer",
    9: "NonTransferable",
    10: "InterestBearingConfig",
    11: "CpiGuard",
    12: "PermanentDelegate",
    13: "NonTransferableAccount",
    14: "TransferHook",
    15: "TransferHookAccount",
    16: "ConfidentialTransferFeeConfig",
    17: "ConfidentialTransferFeeAmount",
    18: "MetadataPointer",
    19: "TokenMetadata",
    20: "GroupPointer",
    21: "TokenGroup",
    22: "GroupMemberPointer",
    23: "TokenGroupMember",
    24: "ConfidentialMintBurn",
    25: "ScaledUiAmount",
    26: "Pausable",
    27: "PausableAccount",
    28: "PermissionedBurn",
}


class SolanaMintInspector:
    """Read and decode Solana token mint accounts through JSON-RPC."""

    def __init__(
        self,
        settings: Settings,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        self.settings = settings
        self.client = client

    async def inspect(self, mint_address: str) -> MintInspectionResponse:
        normalized_address = normalize_solana_mint_address(mint_address)
        payload = await self._get_account_info(normalized_address)
        result = _mapping(payload.get("result"))
        context = _mapping(result.get("context"))
        value = result.get("value")

        if value is None:
            raise SolanaAccountNotFoundError(
                "Solana account was not found at the confirmed commitment."
            )

        account = _mapping(value)
        owner_program_id = _required_string(account, "owner")
        token_program = _token_program_name(owner_program_id)
        data = _decode_account_data(account.get("data"))
        mint = _decode_mint_data(data, token_program)
        slot = _optional_int(context.get("slot"))
        is_native_mint = (
            normalized_address == NATIVE_MINT_ADDRESS
            and token_program == "spl-token"
        )
        supply_semantics = (
            "native-mint-zero-supply"
            if is_native_mint
            else "standard-mint-supply"
        )
        supply_note = (
            "The Native Mint supply field always reports zero. Wrapped SOL "
            "balances are tracked through native token accounts, not this "
            "mint's public supply."
            if is_native_mint
            else "Supply is the raw confirmed mint supply adjusted by decimals."
        )

        return MintInspectionResponse(
            account=InspectedAccount(
                address=normalized_address,
                owner_program_id=owner_program_id,
                token_program=token_program,
                lamports=_required_int(account, "lamports"),
                space=_optional_int(account.get("space")) or len(data),
                executable=bool(account.get("executable", False)),
                slot=slot or 0,
            ),
            **mint,
            is_native_mint=is_native_mint,
            supply_semantics=supply_semantics,
            supply_note=supply_note,
            source=MintInspectionSource(
                network=self.settings.solana_network,
                rpc_host=_sanitized_rpc_host(self.settings.solana_rpc_url),
            ),
            inspected_at=datetime.now(timezone.utc),
        )

    async def _get_account_info(self, mint_address: str) -> dict[str, Any]:
        parsed_url = urlsplit(self.settings.solana_rpc_url)

        if parsed_url.scheme not in {"http", "https"} or not parsed_url.netloc:
            raise WatchtowerConfigurationError(
                "Solana RPC URL is not configured correctly."
            )

        params = [
            mint_address,
            {
                "encoding": "base64",
                "commitment": "confirmed",
            },
        ]

        if self.client is not None:
            result = await post_solana_rpc(
                self.client,
                self.settings,
                "getAccountInfo",
                params,
            )
        else:
            async with httpx.AsyncClient(
                timeout=self.settings.solana_rpc_timeout_seconds,
            ) as client:
                result = await post_solana_rpc(
                    client,
                    self.settings,
                    "getAccountInfo",
                    params,
                )

        return {"jsonrpc": "2.0", "result": result}


def _token_program_name(owner_program_id: str) -> str:
    if owner_program_id == SPL_TOKEN_PROGRAM_ID:
        return "spl-token"

    if owner_program_id == TOKEN_2022_PROGRAM_ID:
        return "token-2022"

    raise UnsupportedMintAccountError(
        "Account is not owned by the SPL Token or Token-2022 program."
    )


def _decode_account_data(value: Any) -> bytes:
    if (
        not isinstance(value, list)
        or len(value) != 2
        or value[1] != "base64"
        or not isinstance(value[0], str)
    ):
        raise SolanaRpcUpstreamError(
            "Solana RPC did not return base64 account data."
        )

    try:
        return base64.b64decode(value[0], validate=True)
    except (binascii.Error, ValueError) as error:
        raise SolanaRpcUpstreamError(
            "Solana RPC returned invalid base64 account data."
        ) from error


def _decode_mint_data(data: bytes, token_program: str) -> dict[str, Any]:
    if len(data) < MINT_BASE_LENGTH:
        raise InvalidMintAccountError("Mint account data is truncated.")

    if token_program == "spl-token" and len(data) != MINT_BASE_LENGTH:
        raise UnsupportedMintAccountError(
            "SPL Token account is not an 82-byte mint account."
        )

    if token_program == "token-2022":
        if MINT_BASE_LENGTH < len(data) < TOKEN_2022_EXTENSION_OFFSET:
            raise InvalidMintAccountError(
                "Token-2022 mint data has an invalid account length."
            )
        if len(data) >= TOKEN_2022_EXTENSION_OFFSET:
            if data[TOKEN_2022_ACCOUNT_TYPE_OFFSET] != ACCOUNT_TYPE_MINT:
                raise UnsupportedMintAccountError(
                    "Token-2022 account is not a mint account."
                )

    supply_raw = struct.unpack_from("<Q", data, 36)[0]
    decimals = data[44]
    initialized_byte = data[45]
    is_initialized = (
        bool(initialized_byte) if initialized_byte in {0, 1} else None
    )
    extensions = (
        _decode_extensions(data)
        if token_program == "token-2022"
        and len(data) >= TOKEN_2022_EXTENSION_OFFSET
        else []
    )

    return {
        "mint_authority": _decode_authority(data, 0, 4),
        "freeze_authority": _decode_authority(data, 46, 50),
        "decimals": decimals,
        "is_initialized": is_initialized,
        "supply_raw": str(supply_raw),
        "supply_ui": _ui_supply(supply_raw, decimals),
        "extensions": extensions,
    }


def _decode_authority(data: bytes, option_offset: int, key_offset: int) -> AuthorityState:
    tag = struct.unpack_from("<I", data, option_offset)[0]

    if tag == 0:
        return AuthorityState(status="revoked")

    if tag != 1:
        return AuthorityState(status="unknown")

    return AuthorityState(
        status="present",
        address=encode_base58(data[key_offset : key_offset + 32]),
    )


def _ui_supply(raw_supply: int, decimals: int) -> str:
    value = Decimal(raw_supply).scaleb(-decimals)
    return format(value, "f")


def _decode_extensions(data: bytes) -> list[MintExtensionInfo]:
    extensions: list[MintExtensionInfo] = []
    offset = TOKEN_2022_EXTENSION_OFFSET

    while offset < len(data):
        remaining = data[offset:]
        if not any(remaining):
            break

        if len(remaining) < 4:
            raise InvalidMintAccountError(
                "Token-2022 extension header is truncated."
            )

        type_id, length = struct.unpack_from("<HH", data, offset)
        offset += 4
        end = offset + length

        if end > len(data):
            raise InvalidMintAccountError(
                "Token-2022 extension data is truncated."
            )

        extension_data = data[offset:end]
        name, decoded, details = _extension_details(type_id, extension_data)
        extensions.append(
            MintExtensionInfo(
                type_id=type_id,
                name=name,
                data_length=length,
                decoded=decoded,
                details=details,
            )
        )
        offset = end

    return extensions


def _extension_details(
    type_id: int,
    data: bytes,
) -> tuple[str, bool, dict[str, Any]]:
    name = EXTENSION_NAMES.get(type_id, f"UnknownExtension({type_id})")

    if type_id == 3 and len(data) >= 32:
        return name, True, _optional_key_details("close_authority", data[:32])

    if type_id == 6 and len(data) >= 1:
        state = {1: "initialized", 2: "frozen"}.get(data[0], "unknown")
        return name, True, {"default_state": state}

    if type_id == 12 and len(data) >= 32:
        return name, True, _optional_key_details("delegate", data[:32])

    if type_id == 14 and len(data) >= 64:
        return name, True, {
            **_optional_key_details("authority", data[:32]),
            **_optional_key_details("program_id", data[32:64]),
        }

    if type_id == 18 and len(data) >= 64:
        return name, True, {
            **_optional_key_details("authority", data[:32]),
            **_optional_key_details("metadata_address", data[32:64]),
        }

    if type_id == 20 and len(data) >= 64:
        return name, True, {
            **_optional_key_details("authority", data[:32]),
            **_optional_key_details("group_address", data[32:64]),
        }

    if type_id == 22 and len(data) >= 64:
        return name, True, {
            **_optional_key_details("authority", data[:32]),
            **_optional_key_details("member_address", data[32:64]),
        }

    return name, type_id in EXTENSION_NAMES, {}


def _optional_key_details(field: str, value: bytes) -> dict[str, Any]:
    if not any(value):
        return {f"{field}_status": "revoked", field: None}

    return {
        f"{field}_status": "present",
        field: encode_base58(value),
    }


def _mapping(value: Any) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def _required_string(data: dict[str, Any], field: str) -> str:
    value = data.get(field)

    if not isinstance(value, str) or not value:
        raise SolanaRpcUpstreamError(
            f"Solana RPC response is missing '{field}'."
        )

    return value


def _required_int(data: dict[str, Any], field: str) -> int:
    value = _optional_int(data.get(field))

    if value is None:
        raise SolanaRpcUpstreamError(
            f"Solana RPC response is missing '{field}'."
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


def _sanitized_rpc_host(url: str) -> str:
    hostname = urlsplit(url).hostname

    if hostname is None:
        raise WatchtowerConfigurationError(
            "Solana RPC URL does not contain a valid host."
        )

    return hostname
