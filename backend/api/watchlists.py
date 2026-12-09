from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Path, Query, Request, Response

from api.schemas import (
    ErrorResponse,
    WatchEventListResponse,
    WatchlistCreateRequest,
    WatchlistDetailResponse,
    WatchlistListResponse,
    WatchlistTargetCreateRequest,
    WatchlistTargetRecord,
    WatchlistTargetUpdateRequest,
    WatchlistUpdateRequest,
    WatchlistMonitorHealth,
    WatchlistMonitorResponse,
    WatchlistMonitorUpdateRequest,
    WatchTargetScanResponse,
    WatchTargetSnapshotListResponse,
)
from watchlists.errors import WatchlistError
from watchlists.service import WatchlistService

router = APIRouter(prefix="/watchlists", tags=["watchlists"])

WatchlistId = Annotated[
    str,
    Path(
        min_length=32,
        max_length=32,
        pattern=r"^[a-f0-9]{32}$",
        description="Persistent watchlist identifier.",
    ),
]
TargetId = Annotated[
    str,
    Path(
        min_length=32,
        max_length=32,
        pattern=r"^[a-f0-9]{32}$",
        description="Persistent watchlist target identifier.",
    ),
]
TargetTypeFilter = Literal["wallet", "mint", "program"]
NetworkFilter = Literal["devnet", "mainnet-beta", "testnet", "custom"]


def get_watchlist_service(request: Request) -> WatchlistService:
    return request.app.state.watchlist_service


def _raise_watchlist_error(error: WatchlistError) -> None:
    raise HTTPException(
        status_code=error.status_code,
        detail=error.message,
    ) from error


@router.get(
    "",
    response_model=WatchlistListResponse,
    summary="List active watchlists",
)
def list_watchlists(
    service: Annotated[WatchlistService, Depends(get_watchlist_service)],
) -> WatchlistListResponse:
    try:
        return service.list_watchlists()
    except WatchlistError as error:
        _raise_watchlist_error(error)


@router.post(
    "",
    response_model=WatchlistDetailResponse,
    status_code=201,
    summary="Create a watchlist",
    responses={409: {"model": ErrorResponse, "description": "Duplicate name."}},
)
def create_watchlist(
    payload: WatchlistCreateRequest,
    service: Annotated[WatchlistService, Depends(get_watchlist_service)],
) -> WatchlistDetailResponse:
    try:
        return service.create_watchlist(payload)
    except WatchlistError as error:
        _raise_watchlist_error(error)


@router.get(
    "/monitor",
    response_model=WatchlistMonitorResponse,
    summary="Read automated watchlist monitoring configuration and health",
)
def get_monitor(
    request: Request,
) -> WatchlistMonitorResponse:
    try:
        return request.app.state.watchlist_monitor.response()
    except WatchlistError as error:
        _raise_watchlist_error(error)


@router.patch(
    "/monitor",
    response_model=WatchlistMonitorResponse,
    summary="Update automated watchlist monitoring configuration",
)
def update_monitor(
    payload: WatchlistMonitorUpdateRequest,
    request: Request,
) -> WatchlistMonitorResponse:
    try:
        request.app.state.watchlist_service.update_monitor_config(payload)
        request.app.state.watchlist_monitor.notify_configuration_changed()
        return request.app.state.watchlist_monitor.response()
    except WatchlistError as error:
        _raise_watchlist_error(error)


@router.get(
    "/monitor/health",
    response_model=WatchlistMonitorHealth,
    summary="Read automated watchlist monitoring health",
)
def get_monitor_health(
    request: Request,
) -> WatchlistMonitorHealth:
    try:
        return request.app.state.watchlist_monitor.response().health
    except WatchlistError as error:
        _raise_watchlist_error(error)


@router.post(
    "/targets/{target_id}/scan",
    response_model=WatchTargetScanResponse,
    summary="Scan one watchlist target on demand",
    responses={
        404: {"model": ErrorResponse, "description": "Target not found."},
        422: {
            "model": ErrorResponse,
            "description": "Target network does not match the configured RPC.",
        },
    },
)
async def scan_target(
    target_id: TargetId,
    service: Annotated[WatchlistService, Depends(get_watchlist_service)],
) -> WatchTargetScanResponse:
    try:
        return await service.scan_target(target_id)
    except WatchlistError as error:
        _raise_watchlist_error(error)


@router.get(
    "/targets/{target_id}/scans",
    response_model=WatchTargetSnapshotListResponse,
    summary="List historical scans for one target",
)
def list_target_scans(
    target_id: TargetId,
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    service: WatchlistService = Depends(get_watchlist_service),
) -> WatchTargetSnapshotListResponse:
    try:
        return service.list_scans(target_id, limit=limit, offset=offset)
    except WatchlistError as error:
        _raise_watchlist_error(error)


@router.get(
    "/targets/{target_id}/events",
    response_model=WatchEventListResponse,
    summary="List change events for one target",
)
def list_target_events(
    target_id: TargetId,
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    service: WatchlistService = Depends(get_watchlist_service),
) -> WatchEventListResponse:
    try:
        return service.list_events(target_id, limit=limit, offset=offset)
    except WatchlistError as error:
        _raise_watchlist_error(error)


@router.get(
    "/{watchlist_id}",
    response_model=WatchlistDetailResponse,
    summary="Retrieve a watchlist and filtered targets",
    responses={404: {"model": ErrorResponse, "description": "Not found."}},
)
def get_watchlist(
    watchlist_id: WatchlistId,
    target_type: TargetTypeFilter | None = Query(default=None),
    network: NetworkFilter | None = Query(default=None),
    active: bool | None = Query(default=None),
    service: WatchlistService = Depends(get_watchlist_service),
) -> WatchlistDetailResponse:
    try:
        return service.get_watchlist(
            watchlist_id,
            target_type=target_type,
            network=network,
            active=active,
        )
    except WatchlistError as error:
        _raise_watchlist_error(error)


@router.patch(
    "/{watchlist_id}",
    response_model=WatchlistDetailResponse,
    summary="Update a watchlist",
)
def update_watchlist(
    watchlist_id: WatchlistId,
    payload: WatchlistUpdateRequest,
    service: Annotated[WatchlistService, Depends(get_watchlist_service)],
) -> WatchlistDetailResponse:
    try:
        return service.update_watchlist(watchlist_id, payload)
    except WatchlistError as error:
        _raise_watchlist_error(error)


@router.delete(
    "/{watchlist_id}",
    status_code=204,
    summary="Soft-delete a watchlist and preserve scan history",
)
def delete_watchlist(
    watchlist_id: WatchlistId,
    service: Annotated[WatchlistService, Depends(get_watchlist_service)],
) -> Response:
    try:
        service.delete_watchlist(watchlist_id)
        return Response(status_code=204)
    except WatchlistError as error:
        _raise_watchlist_error(error)


@router.post(
    "/{watchlist_id}/targets",
    response_model=WatchlistTargetRecord,
    status_code=201,
    summary="Add a wallet, mint or program target",
    responses={
        409: {
            "model": ErrorResponse,
            "description": "Target already exists.",
        },
    },
)
def add_target(
    watchlist_id: WatchlistId,
    payload: WatchlistTargetCreateRequest,
    service: Annotated[WatchlistService, Depends(get_watchlist_service)],
) -> WatchlistTargetRecord:
    try:
        return service.add_target(watchlist_id, payload)
    except WatchlistError as error:
        _raise_watchlist_error(error)


@router.patch(
    "/{watchlist_id}/targets/{target_id}",
    response_model=WatchlistTargetRecord,
    summary="Update a watchlist target",
)
def update_target(
    watchlist_id: WatchlistId,
    target_id: TargetId,
    payload: WatchlistTargetUpdateRequest,
    service: Annotated[WatchlistService, Depends(get_watchlist_service)],
) -> WatchlistTargetRecord:
    try:
        return service.update_target(watchlist_id, target_id, payload)
    except WatchlistError as error:
        _raise_watchlist_error(error)


@router.delete(
    "/{watchlist_id}/targets/{target_id}",
    status_code=204,
    summary="Soft-delete a target and preserve scan history",
)
def delete_target(
    watchlist_id: WatchlistId,
    target_id: TargetId,
    service: Annotated[WatchlistService, Depends(get_watchlist_service)],
) -> Response:
    try:
        service.delete_target(watchlist_id, target_id)
        return Response(status_code=204)
    except WatchlistError as error:
        _raise_watchlist_error(error)
