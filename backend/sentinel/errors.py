class SentinelError(Exception):
    """Base error with a safe API representation."""

    code = "sentinel_error"
    status_code = 502

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


class InvestigationSourceNotFoundError(SentinelError):
    code = "source_not_found"
    status_code = 404


class DueDiligenceNetworkMismatchError(SentinelError):
    code = "network_mismatch"
    status_code = 422


class DueDiligenceTimeoutError(SentinelError):
    code = "due_diligence_timeout"
    status_code = 504


class AIProviderNotConfiguredError(SentinelError):
    code = "ai_provider_not_configured"
    status_code = 503


class AIProviderAuthenticationError(SentinelError):
    code = "ai_provider_authentication_error"
    status_code = 503


class AIProviderRateLimitError(SentinelError):
    code = "ai_provider_rate_limited"
    status_code = 429


class AIProviderTimeoutError(SentinelError):
    code = "ai_provider_timeout"
    status_code = 504


class AIProviderUpstreamError(SentinelError):
    code = "ai_provider_error"
    status_code = 502


class InvalidAIResponseError(SentinelError):
    code = "invalid_ai_response"
    status_code = 502


class UnsupportedAIVerdictError(InvalidAIResponseError):
    code = "unsupported_ai_verdict"


class InvalidEvidenceReferenceError(InvalidAIResponseError):
    code = "invalid_evidence_reference"


class InvestigationStorageError(SentinelError):
    code = "investigation_storage_error"
    status_code = 500
