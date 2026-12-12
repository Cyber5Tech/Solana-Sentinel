import logging
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Path, Query, Request
from fastapi.responses import JSONResponse

from api.schemas import (
    DueDiligenceListResponse,
    DueDiligenceRequest,
    ErrorResponse,
    InvestigationListResponse,
    InvestigationReport,
    InvestigationRequest,
    TokenDueDiligenceReport,
)
from config import Settings
from sentinel.due_diligence import DueDiligenceService
from sentinel.errors import SentinelError
from sentinel.investigation import InvestigationService
from storage.errors import InvestigationPersistenceError
from watchtower.addresses import normalize_solana_mint_address

router = APIRouter(prefix="/sentinel", tags=["sentinel"])
logger = logging.getLogger(__name__)

InvestigationId = Annotated[
    str,
    Path(
        min_length=32,
        max_length=32,
        pattern=r"^[a-f0-9]{32}$",
        description="Persistent investigation identifier.",
    ),
]
SourceType = Literal["alert", "evaluation"]
NetworkFilter = Literal["devnet", "mainnet-beta", "testnet", "custom"]


def get_investigation_service(request: Request) -> InvestigationService:
    settings: Settings = request.app.state.settings
    return InvestigationService(
        settings,
        request.app.state.alert_repository,
        request.app.state.investigation_repository,
    )


def get_due_diligence_service(request: Request) -> DueDiligenceService:
    settings: Settings = request.app.state.settings
    return DueDiligenceService(
        settings,
        request.app.state.alert_repository,
        request.app.state.intelligence_repository,
        request.app.state.due_diligence_repository,
    )


def _sentinel_error_response(error: SentinelError) -> JSONResponse:
    return JSONResponse(
        status_code=error.status_code,
        content={
            "detail": error.message,
            "code": error.code,
        },
    )


@router.post(
    "/investigate",
    response_model=InvestigationReport,
    status_code=201,
    summary="Investigate an alert or historical evaluation",
    responses={
        404: {"model": ErrorResponse, "description": "Source not found."},
        429: {"model": ErrorResponse, "description": "AI provider rate limit."},
        502: {
            "model": ErrorResponse,
            "description": "AI provider or response validation failed.",
        },
        503: {
            "model": ErrorResponse,
            "description": "AI provider is not configured or unavailable.",
        },
        504: {"model": ErrorResponse, "description": "AI provider timed out."},
    },
)
async def investigate(
    payload: InvestigationRequest,
    service: Annotated[
        InvestigationService,
        Depends(get_investigation_service),
    ],
) -> InvestigationReport:
    """Generate and persist one evidence-grounded investigation report."""

    try:
        return await service.investigate(payload)
    except SentinelError as error:
        logger.warning(
            "Sentinel investigation failed with %s",
            error.code,
        )
        return _sentinel_error_response(error)


@router.post(
    "/due-diligence",
    response_model=TokenDueDiligenceReport,
    status_code=201,
    summary="Run a token due-diligence investigation",
    responses={
        422: {
            "model": ErrorResponse,
            "description": "Network or token input is invalid.",
        },
        429: {"model": ErrorResponse, "description": "AI provider rate limit."},
        502: {
            "model": ErrorResponse,
            "description": "Provider, collection or response validation failed.",
        },
        503: {
            "model": ErrorResponse,
            "description": "AI provider is not configured or unavailable.",
        },
        504: {"model": ErrorResponse, "description": "AI provider timed out."},
    },
)
async def investigate_due_diligence(
    payload: DueDiligenceRequest,
    service: Annotated[
        DueDiligenceService,
        Depends(get_due_diligence_service),
    ],
) -> TokenDueDiligenceReport:
    """Collect existing evidence, run the agent, validate and persist it."""

    try:
        return await service.investigate(payload)
    except SentinelError as error:
        logger.warning(
            "Token due diligence failed with %s",
            error.code,
        )
        return _sentinel_error_response(error)


@router.get(
    "/due-diligence",
    response_model=DueDiligenceListResponse,
    summary="List immutable token due-diligence reports",
)
def list_due_diligence(
    request: Request,
    mint_address: str | None = Query(default=None, min_length=32, max_length=44),
    network: NetworkFilter | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
) -> DueDiligenceListResponse:
    normalized_mint = None
    if mint_address is not None:
        try:
            normalized_mint = normalize_solana_mint_address(mint_address)
        except ValueError as error:
            raise HTTPException(
                status_code=422,
                detail="Invalid Solana token mint address.",
            ) from error
    try:
        return request.app.state.due_diligence_repository.list(
            mint_address=normalized_mint,
            network=network,
            limit=limit,
            offset=offset,
        )
    except InvestigationPersistenceError as error:
        raise HTTPException(
            status_code=500,
            detail="Due-diligence history is unavailable.",
        ) from error


@router.get(
    "/due-diligence/{report_id}",
    response_model=TokenDueDiligenceReport,
    summary="Retrieve one immutable token due-diligence report",
)
def get_due_diligence(
    request: Request,
    report_id: InvestigationId,
) -> TokenDueDiligenceReport:
    try:
        report = request.app.state.due_diligence_repository.get(report_id)
    except InvestigationPersistenceError as error:
        raise HTTPException(
            status_code=500,
            detail="Due-diligence history is unavailable.",
        ) from error
    if report is None:
        raise HTTPException(
            status_code=404,
            detail="Due-diligence report not found.",
        )
    return report


@router.get(
    "/investigations",
    response_model=InvestigationListResponse,
    summary="List persisted Sentinel investigations",
)
def list_investigations(
    request: Request,
    source_type: SourceType | None = Query(default=None),
    source_id: str | None = Query(
        default=None,
        min_length=32,
        max_length=32,
        pattern=r"^[a-f0-9]{32}$",
    ),
    mint_address: str | None = Query(default=None, min_length=32, max_length=44),
    network: NetworkFilter | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
) -> InvestigationListResponse:
    """Return immutable investigation history."""

    normalized_mint = None
    if mint_address is not None:
        try:
            normalized_mint = normalize_solana_mint_address(mint_address)
        except ValueError as error:
            raise HTTPException(
                status_code=422,
                detail="Invalid Solana token mint address.",
            ) from error

    try:
        return request.app.state.investigation_repository.list(
            source_type=source_type,
            source_id=source_id,
            mint_address=normalized_mint,
            network=network,
            limit=limit,
            offset=offset,
        )
    except InvestigationPersistenceError as error:
        raise HTTPException(
            status_code=500,
            detail="Investigation history is unavailable.",
        ) from error


@router.get(
    "/investigations/{investigation_id}",
    response_model=InvestigationReport,
    summary="Retrieve a persisted investigation",
    responses={404: {"model": ErrorResponse, "description": "Report not found."}},
)
def get_investigation(
    request: Request,
    investigation_id: InvestigationId,
) -> InvestigationReport:
    """Return one exact validated investigation report."""

    try:
        report = request.app.state.investigation_repository.get(
            investigation_id
        )
    except InvestigationPersistenceError as error:
        raise HTTPException(
            status_code=500,
            detail="Investigation history is unavailable.",
        ) from error
    if report is None:
        raise HTTPException(
            status_code=404,
            detail="Investigation not found.",
        )
    return report
