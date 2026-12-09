class WatchtowerError(Exception):
    """Base error with a safe API representation."""

    code = "watchtower_error"
    status_code = 502

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


class WatchtowerConfigurationError(WatchtowerError):
    code = "configuration_error"
    status_code = 503


class TokenNotFoundError(WatchtowerError):
    code = "token_not_found"
    status_code = 404


class CoinGeckoAuthenticationError(WatchtowerError):
    code = "authentication_error"
    status_code = 503


class CoinGeckoRateLimitError(WatchtowerError):
    code = "rate_limited"
    status_code = 429

    def __init__(self, message: str, retry_after: int | None = None) -> None:
        super().__init__(message)
        self.retry_after = retry_after


class CoinGeckoTimeoutError(WatchtowerError):
    code = "upstream_timeout"
    status_code = 504


class CoinGeckoUpstreamError(WatchtowerError):
    code = "upstream_error"
    status_code = 502


class InvalidCoinGeckoResponseError(WatchtowerError):
    code = "invalid_upstream_response"
    status_code = 502


class SolanaAccountNotFoundError(WatchtowerError):
    code = "account_not_found"
    status_code = 404


class UnsupportedMintAccountError(WatchtowerError):
    code = "unsupported_mint_account"
    status_code = 422


class InvalidMintAccountError(WatchtowerError):
    code = "invalid_mint_account"
    status_code = 422


class SolanaRpcTimeoutError(WatchtowerError):
    code = "solana_rpc_timeout"
    status_code = 504


class SolanaRpcDeadlineError(WatchtowerError):
    code = "solana_rpc_deadline"
    status_code = 504


class SolanaRpcUpstreamError(WatchtowerError):
    code = "solana_rpc_error"
    status_code = 502


class SolanaRpcRateLimitError(WatchtowerError):
    code = "solana_rpc_rate_limited"
    status_code = 429

    def __init__(self, message: str, retry_after: int | None = None) -> None:
        super().__init__(message)
        self.retry_after = retry_after


class SolanaRpcAuthenticationError(WatchtowerError):
    code = "solana_rpc_authentication_error"
    status_code = 503


class HolderAnalysisDeadlineError(WatchtowerError):
    code = "holder_analysis_timeout"
    status_code = 504


class SolanaRpcScanLimitError(WatchtowerError):
    code = "solana_rpc_scan_limit"
    status_code = 503
