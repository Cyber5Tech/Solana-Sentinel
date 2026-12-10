class ThreatIntelligenceError(Exception):
    """Base error with a safe public representation."""

    code = "threat_intelligence_error"
    status_code = 502

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


class IntelligenceStorageError(ThreatIntelligenceError):
    code = "intelligence_storage_error"
    status_code = 500
