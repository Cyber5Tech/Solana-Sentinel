import uuid
from datetime import datetime, timezone

import httpx

from api.schemas.threat_intelligence import (
    IntelligenceSubject,
    IntelligenceProvidersResponse,
    IntelligenceProviderStatus,
    ThreatIntelligenceLookupRequest,
    ThreatIntelligenceLookupResponse,
)
from config import Settings
from storage.intelligence_repository import IntelligenceRepository

from .errors import (
    ThreatIntelligenceError,
    ThreatIntelligenceConfigurationError,
    UnsupportedIntelligenceNetworkError,
    UnsupportedIntelligenceSubjectError,
)
from .goplus import (
    GOPLUS_ATTRIBUTION,
    GOPLUS_KNOWN_LIMITATIONS,
    GoPlusAccessTokenProvider,
    GoPlusMintIntelligenceAdapter,
    GoPlusWalletIntelligenceAdapter,
)


class ThreatIntelligenceService:
    """Dispatch read-only lookups through provider-specific adapters."""

    def __init__(
        self,
        settings: Settings,
        client: httpx.AsyncClient | None = None,
        repository: IntelligenceRepository | None = None,
    ) -> None:
        self.settings = settings
        self.repository = repository
        authenticator = GoPlusAccessTokenProvider(settings)
        self.adapters = {
            "mint": GoPlusMintIntelligenceAdapter(
                settings,
                client=client,
                authenticator=authenticator,
            ),
            "wallet": GoPlusWalletIntelligenceAdapter(
                settings,
                client=client,
                authenticator=authenticator,
            ),
        }

    async def lookup(
        self,
        request: ThreatIntelligenceLookupRequest,
    ) -> ThreatIntelligenceLookupResponse:
        lookup_id = uuid.uuid4().hex
        requested_at = datetime.now(timezone.utc)
        if request.network != "mainnet-beta":
            error = UnsupportedIntelligenceNetworkError(
                "External threat intelligence currently supports Mainnet Beta only."
            )
            self._record_failure(
                lookup_id,
                request,
                error,
                requested_at,
            )
            raise error
        if not self.settings.goplus_enabled:
            error = ThreatIntelligenceConfigurationError(
                "External threat intelligence is disabled."
            )
            self._record_failure(
                lookup_id,
                request,
                error,
                requested_at,
            )
            raise error
        if self.settings.goplus_authentication_mode == "unconfigured":
            message = "GoPlus intelligence is not configured."
            if self.settings.goplus_api_key:
                message = (
                    "GoPlus app credentials require GOPLUS_APP_SECRET, "
                    "or configure GOPLUS_ACCESS_TOKEN."
                )
            error = ThreatIntelligenceConfigurationError(message)
            self._record_failure(
                lookup_id,
                request,
                error,
                requested_at,
            )
            raise error
        adapter = self.adapters.get(request.subject_type)
        if adapter is None:
            error = UnsupportedIntelligenceSubjectError(
                "This Solana subject type is not supported."
            )
            self._record_failure(
                lookup_id,
                request,
                error,
                requested_at,
            )
            raise error
        subject = IntelligenceSubject(
            subject_type=request.subject_type,
            address=request.address,
            network=request.network,
        )
        try:
            result = await adapter.lookup(subject)
        except ThreatIntelligenceError as error:
            self._record_failure(
                lookup_id,
                request,
                error,
                requested_at,
            )
            raise

        response = ThreatIntelligenceLookupResponse(
            lookup_id=lookup_id,
            requested_at=requested_at,
            completed_at=datetime.now(timezone.utc),
            subject=subject,
            status=result.status,
            providers=[result],
        )
        if self.repository is not None:
            self.repository.record_success(lookup_id, response)
        return response

    def provider_status(self) -> IntelligenceProvidersResponse:
        latest = (
            self.repository.latest_attempt("goplus")
            if self.repository is not None
            else None
        )
        health = (
            self.repository.provider_health("goplus")
            if self.repository is not None
            else {"last_success_at": None, "last_failure_at": None}
        )
        configured = self.settings.goplus_authentication_mode != "unconfigured"
        if not self.settings.goplus_enabled or not configured:
            live_status = "unconfigured"
        elif latest is None:
            live_status = "configured_unverified"
        elif latest.error_code is not None:
            live_status = "degraded"
        else:
            live_status = "operational"
        return IntelligenceProvidersResponse(
            items=[
                IntelligenceProviderStatus(
                    provider_id="goplus",
                    provider_name=GOPLUS_ATTRIBUTION.provider_name,
                    enabled=self.settings.goplus_enabled,
                    configured=configured,
                    authentication_mode=self.settings.goplus_authentication_mode,
                    live_status=live_status,
                    supported_subject_types=["mint", "wallet"],
                    last_success_at=health["last_success_at"],
                    last_failure_at=health["last_failure_at"],
                    last_provider_code=(
                        latest.provider_code if latest is not None else None
                    ),
                    last_provider_message=(
                        latest.provider_message if latest is not None else None
                    ),
                    known_limitations=list(GOPLUS_KNOWN_LIMITATIONS),
                )
            ]
        )

    def _record_failure(
        self,
        lookup_id: str,
        request: ThreatIntelligenceLookupRequest,
        error: ThreatIntelligenceError,
        requested_at: datetime,
    ) -> None:
        if self.repository is None:
            return
        self.repository.record_failure(
            lookup_id,
            request,
            error,
            requested_at=requested_at,
            completed_at=datetime.now(timezone.utc),
        )
