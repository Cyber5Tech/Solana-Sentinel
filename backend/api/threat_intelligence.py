import logging
from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException, Path, Query, Request

from api.schemas import (
    ErrorResponse,
    IntelligenceHistoryListResponse,
    IntelligenceLookupDetailResponse,
)
from threat_intelligence.errors import ThreatIntelligenceError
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

@router.get(
    "/history",
    response_model=IntelligenceHistoryListResponse,
    summary="List persisted external intelligence observations",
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
    summary="Retrieve one historical external intelligence observation",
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
            detail="Intelligence observation not found.",
        )
    return detail


def _raise_threat_intelligence_error(
    error: ThreatIntelligenceError,
) -> None:
    logger.warning(
        "Historical intelligence request failed with %s",
        error.code,
    )
    raise HTTPException(
        status_code=error.status_code,
        detail=error.message,
    ) from error
