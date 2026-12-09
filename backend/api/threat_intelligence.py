import logging
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Path, Query, Request

from api.schemas import (
    ErrorResponse,
    IntelligenceHistoryListResponse,
    IntelligenceLookupDetailResponse,
    IntelligenceProvidersResponse,
    ThreatIntelligenceLookupRequest,
    ThreatIntelligenceLookupResponse,
)
from config import Settings
from threat_intelligence.errors import (
    IntelligenceRateLimitError,
    ThreatIntelligenceError,
)
from threat_intelligence.service import ThreatIntelligenceService
from watchtower.addresses import normalize_solana_address

router = APIRouter(
    prefix="/threat-intelligence",
    tags=["threat-intelligence"],
)
logger = logging.getLogger(__name__)
LookupId = Annotated[
    str,
    Path(
        min_length=32,
        max_length=32,
        pattern=r"^[a-f0-9]{32}$",
    ),
]


def get_threat_intelligence_service(
    request: Request,
) -> ThreatIntelligenceService:
    settings: Settings = request.app.state.settings
    return ThreatIntelligenceService(
        settings,
        repository=request.app.state.intelligence_repository,
    )


@router.get(
    "/providers",
    response_model=IntelligenceProvidersResponse,
    summary="Read external intelligence provider configuration and health",
)
def list_providers(
    request: Request,
) -> IntelligenceProvidersResponse:
    try:
        service = ThreatIntelligenceService(
            request.app.state.settings,
            repository=request.app.state.intelligence_repository,
        )
        return service.provider_status()
    except ThreatIntelligenceError as error:
        _raise_threat_intelligence_error(error)


@router.get(
    "/history",
    response_model=IntelligenceHistoryListResponse,
    summary="List persisted external intelligence lookups",
)
def list_history(
    request: Request,
    subject_type: Literal["mint", "wallet"] | None = Query(default=None),
    address: str | None = Query(default=None, min_length=32, max_length=44),
    status: Literal["complete", "partial", "unavailable"] | None = Query(
        default=None
    ),
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
) -> IntelligenceHistoryListResponse:
    normalized_address = None
    if address:
        try:
            normalized_address = normalize_solana_address(address)
        except ValueError as error:
            raise HTTPException(
                status_code=422,
                detail="Invalid Solana public key.",
            ) from error
    try:
        return request.app.state.intelligence_repository.list_lookups(
            subject_type=subject_type,
            subject_address=normalized_address,
            status=status,
            limit=limit,
            offset=offset,
        )
    except ThreatIntelligenceError as error:
        _raise_threat_intelligence_error(error)


@router.get(
    "/history/{lookup_id}",
    response_model=IntelligenceLookupDetailResponse,
    summary="Retrieve one external intelligence lookup",
    responses={404: {"model": ErrorResponse, "description": "Not found."}},
)
def get_history_lookup(
    request: Request,
    lookup_id: LookupId,
) -> IntelligenceLookupDetailResponse:
    try:
        detail = request.app.state.intelligence_repository.get_lookup(
            lookup_id
        )
    except ThreatIntelligenceError as error:
        _raise_threat_intelligence_error(error)
    if detail is None:
        raise HTTPException(
            status_code=404,
            detail="Intelligence lookup not found.",
        )
    return detail


@router.post(
    "/lookup",
    response_model=ThreatIntelligenceLookupResponse,
    summary="Retrieve normalized third-party Solana intelligence",
    responses={
        422: {
            "model": ErrorResponse,
            "description": "Unsupported address, subject type or network.",
        },
        429: {
            "model": ErrorResponse,
            "description": "Provider rate limit exceeded.",
        },
        502: {
            "model": ErrorResponse,
            "description": "Provider unavailable or malformed response.",
        },
        503: {
            "model": ErrorResponse,
            "description": "Intelligence provider is disabled or unconfigured.",
        },
        504: {
            "model": ErrorResponse,
            "description": "Provider timeout.",
        },
    },
)
async def lookup_threat_intelligence(
    payload: ThreatIntelligenceLookupRequest,
    service: Annotated[
        ThreatIntelligenceService,
        Depends(get_threat_intelligence_service),
    ],
) -> ThreatIntelligenceLookupResponse:
    """Return provider-attributed claims without creating a security verdict."""

    try:
        return await service.lookup(payload)
    except ThreatIntelligenceError as error:
        _raise_threat_intelligence_error(error)


def _raise_threat_intelligence_error(
    error: ThreatIntelligenceError,
) -> None:
    headers = None
    if (
        isinstance(error, IntelligenceRateLimitError)
        and error.retry_after is not None
    ):
        headers = {"Retry-After": str(error.retry_after)}
    logger.warning(
        "Threat intelligence request failed with %s "
        "(provider_code=%s provider_message=%s)",
        error.code,
        error.provider_code,
        error.provider_message,
    )
    detail = error.message
    if error.provider_code:
        detail = f"{detail} Provider code: {error.provider_code}."
    if error.provider_message:
        detail = f"{detail} Provider message: {error.provider_message}"
    raise HTTPException(
        status_code=error.status_code,
        detail=detail,
        headers=headers,
    ) from error
