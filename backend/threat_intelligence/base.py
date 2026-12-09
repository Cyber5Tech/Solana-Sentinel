from typing import Protocol

from api.schemas.threat_intelligence import (
    IntelligenceSubject,
    IntelligenceSubjectType,
    ProviderIntelligenceResult,
)


class ThreatIntelligenceProvider(Protocol):
    provider_id: str
    supported_subject_types: tuple[IntelligenceSubjectType, ...]

    async def lookup(
        self,
        subject: IntelligenceSubject,
    ) -> ProviderIntelligenceResult:
        """Return normalized third-party intelligence for one subject."""
