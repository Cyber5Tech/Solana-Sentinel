class ThreatIntelligenceError(Exception):
    """Base error with a safe public representation."""

    code = "threat_intelligence_error"
    status_code = 502

    def __init__(
        self,
        message: str,
        *,
        provider_code: str | None = None,
        provider_message: str | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.provider_code = provider_code
        self.provider_message = provider_message


class ThreatIntelligenceConfigurationError(ThreatIntelligenceError):
    code = "threat_intelligence_not_configured"
    status_code = 503


class UnsupportedIntelligenceNetworkError(ThreatIntelligenceError):
    code = "unsupported_intelligence_network"
    status_code = 422


class UnsupportedIntelligenceSubjectError(ThreatIntelligenceError):
    code = "unsupported_intelligence_subject"
    status_code = 422


class IntelligenceAuthenticationError(ThreatIntelligenceError):
    code = "intelligence_authentication_error"
    status_code = 503


class IntelligenceRateLimitError(ThreatIntelligenceError):
    code = "intelligence_rate_limited"
    status_code = 429

    def __init__(
        self,
        message: str,
        retry_after: int | None = None,
        *,
        provider_code: str | None = None,
        provider_message: str | None = None,
    ) -> None:
        super().__init__(
            message,
            provider_code=provider_code,
            provider_message=provider_message,
        )
        self.retry_after = retry_after


class IntelligenceTimeoutError(ThreatIntelligenceError):
    code = "intelligence_timeout"
    status_code = 504


class IntelligenceUpstreamError(ThreatIntelligenceError):
    code = "intelligence_upstream_error"
    status_code = 502


class InvalidIntelligenceResponseError(ThreatIntelligenceError):
    code = "invalid_intelligence_response"
    status_code = 502


class IntelligenceStorageError(ThreatIntelligenceError):
    code = "intelligence_storage_error"
    status_code = 500
