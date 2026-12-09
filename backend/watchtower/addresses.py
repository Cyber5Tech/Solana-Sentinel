BASE58_ALPHABET = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"
BASE58_INDEX = {character: index for index, character in enumerate(BASE58_ALPHABET)}


def decode_base58(value: str) -> bytes:
    """Decode a base58 string without adding a third-party dependency."""

    number = 0

    for character in value:
        try:
            number = number * 58 + BASE58_INDEX[character]
        except KeyError as error:
            raise ValueError("Address contains non-base58 characters.") from error

    encoded = number.to_bytes((number.bit_length() + 7) // 8, "big") if number else b""
    leading_zeroes = len(value) - len(value.lstrip("1"))
    return (b"\x00" * leading_zeroes) + encoded


def encode_base58(value: bytes) -> str:
    """Encode bytes as base58 without adding a third-party dependency."""

    leading_zeroes = len(value) - len(value.lstrip(b"\x00"))
    number = int.from_bytes(value, "big")
    characters: list[str] = []

    while number:
        number, remainder = divmod(number, 58)
        characters.append(BASE58_ALPHABET[remainder])

    return ("1" * leading_zeroes) + "".join(reversed(characters))


def normalize_solana_address(value: str) -> str:
    """Validate that value is a canonical 32-byte Solana public key."""

    address = value.strip()

    if not 32 <= len(address) <= 44:
        raise ValueError(
            "Solana addresses must contain between 32 and 44 characters."
        )

    try:
        decoded = decode_base58(address)
    except ValueError as error:
        raise ValueError("Solana address must be valid base58.") from error

    if len(decoded) != 32:
        raise ValueError("Solana address must decode to exactly 32 bytes.")

    return address


def normalize_solana_mint_address(value: str) -> str:
    """Retain the mint-specific name while applying generic key validation."""

    return normalize_solana_address(value)
