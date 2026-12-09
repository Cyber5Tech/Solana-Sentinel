from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException, Path, Query, Request

from api.schemas import (
    AlertDetailResponse,
    AlertListResponse,
    AlertStatus,
    AlertStatusUpdateRequest,
    DetectionEvaluationListResponse,
    DetectionEvaluationRecord,
    EvaluationAlertCorrelation,
    ErrorResponse,
)
from storage.errors import InvalidAlertTransitionError
from watchtower.addresses import normalize_solana_mint_address

router = APIRouter(prefix="/watchtower", tags=["alerts"])

AlertId = Annotated[
    str,
    Path(
        min_length=32,
        max_length=32,
        pattern=r"^[a-f0-9]{32}$",
        description="Stable 32-character alert identifier.",
    ),
]
EvaluationId = Annotated[
    str,
    Path(
        min_length=32,
        max_length=32,
        pattern=r"^[a-f0-9]{32}$",
        description="Persistent detection evaluation identifier.",
    ),
]
NetworkFilter = Literal["devnet", "mainnet-beta", "testnet", "custom"]
OverallStatusFilter = Literal[
    "alerts_present",
    "no_alerts",
    "insufficient_data",
]


@router.get(
    "/alerts",
    response_model=AlertListResponse,
    summary="List persistent security alerts",
)
def list_alerts(
    request: Request,
    status: AlertStatus | None = Query(default=None),
    network: NetworkFilter | None = Query(default=None),
    rule_id: str | None = Query(
        default=None,
        min_length=1,
        max_length=64,
        pattern=r"^[A-Z0-9_]+$",
    ),
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
) -> AlertListResponse:
    """Return current alert state with deterministic evidence summaries."""

    items, total = request.app.state.alert_repository.list_alerts(
        status=status,
        network=network,
        rule_id=rule_id,
        limit=limit,
        offset=offset,
    )
    return AlertListResponse(
        items=items,
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get(
    "/alerts/{alert_id}",
    response_model=AlertDetailResponse,
    summary="Retrieve one alert with observations and status history",
    responses={404: {"model": ErrorResponse, "description": "Alert not found."}},
)
def get_alert(request: Request, alert_id: AlertId) -> AlertDetailResponse:
    detail = request.app.state.alert_repository.get_alert_detail(alert_id)
    if detail is None:
        raise HTTPException(status_code=404, detail="Alert not found.")
    return detail


@router.patch(
    "/alerts/{alert_id}/status",
    response_model=AlertDetailResponse,
    summary="Update an alert lifecycle status",
    responses={
        404: {"model": ErrorResponse, "description": "Alert not found."},
        409: {
            "model": ErrorResponse,
            "description": "The requested lifecycle transition is invalid.",
        },
    },
)
def update_alert_status(
    request: Request,
    alert_id: AlertId,
    payload: AlertStatusUpdateRequest,
) -> AlertDetailResponse:
    """Apply a validated lifecycle transition and preserve history."""

    repository = request.app.state.alert_repository
    try:
        alert = repository.update_alert_status(
            alert_id,
            payload.status,
            payload.note,
        )
    except InvalidAlertTransitionError as error:
        raise HTTPException(
            status_code=409,
            detail=str(error),
        ) from error

    if alert is None:
        raise HTTPException(status_code=404, detail="Alert not found.")

    detail = repository.get_alert_detail(alert_id)
    if detail is None:
        raise HTTPException(status_code=404, detail="Alert not found.")
    return detail


@router.get(
    "/evaluations",
    response_model=DetectionEvaluationListResponse,
    summary="List persisted detection evaluations",
)
def list_evaluations(
    request: Request,
    mint_address: str | None = Query(default=None, min_length=32, max_length=44),
    network: NetworkFilter | None = Query(default=None),
    overall_status: OverallStatusFilter | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
) -> DetectionEvaluationListResponse:
    """Return detection history, including insufficient-data evaluations."""

    normalized_mint = None
    if mint_address is not None:
        try:
            normalized_mint = normalize_solana_mint_address(mint_address)
        except ValueError as error:
            raise HTTPException(
                status_code=422,
                detail="Invalid Solana token mint address.",
            ) from error

    return request.app.state.alert_repository.list_evaluations(
        mint_address=normalized_mint,
        network=network,
        overall_status=overall_status,
        limit=limit,
        offset=offset,
    )


@router.get(
    "/evaluations/{evaluation_id}/alerts",
    response_model=EvaluationAlertCorrelation,
    summary="List persistent alerts correlated to one evaluation",
    responses={
        404: {
            "model": ErrorResponse,
            "description": "Detection evaluation not found.",
        },
    },
)
def get_evaluation_alerts(
    request: Request,
    evaluation_id: EvaluationId,
) -> EvaluationAlertCorrelation:
    """Use only verified alert-observation relationships."""

    correlation = request.app.state.alert_repository.get_evaluation_alerts(
        evaluation_id
    )
    if correlation is None:
        raise HTTPException(
            status_code=404,
            detail="Detection evaluation not found.",
        )
    return correlation


@router.get(
    "/evaluations/{evaluation_id}",
    response_model=DetectionEvaluationRecord,
    summary="Retrieve one historical detection evaluation",
    responses={
        404: {
            "model": ErrorResponse,
            "description": "Detection evaluation not found.",
        },
    },
)
def get_evaluation(
    request: Request,
    evaluation_id: EvaluationId,
) -> DetectionEvaluationRecord:
    evaluation = request.app.state.alert_repository.get_evaluation(
        evaluation_id
    )
    if evaluation is None:
        raise HTTPException(
            status_code=404,
            detail="Detection evaluation not found.",
        )
    return evaluation
