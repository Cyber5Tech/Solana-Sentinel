from datetime import datetime, timezone

from fastapi import APIRouter, Request

from config import Settings

from .alerts import router as alerts_router
from .auth import router as auth_router
from .demo import router as demo_router
from .sentinel import router as sentinel_router
from .system import router as system_router
from .threat_intelligence import router as threat_intelligence_router
from .watchlists import router as watchlists_router
from .schemas import (
    ErrorResponse,
    HealthResponse,
    LegacyHealthResponse,
    RootResponse,
)
from .watchtower import router as watchtower_router

api_router = APIRouter(prefix="/api/v1", tags=["v1"])
api_router.include_router(auth_router)
api_router.include_router(watchtower_router)
api_router.include_router(demo_router)
api_router.include_router(alerts_router)
api_router.include_router(sentinel_router)
api_router.include_router(system_router)
api_router.include_router(threat_intelligence_router)
api_router.include_router(watchlists_router)
compatibility_router = APIRouter(tags=["compatibility"])


@api_router.get(
    "/health",
    response_model=HealthResponse,
    summary="Report API health",
    responses={
        500: {
            "model": ErrorResponse,
            "description": "An unexpected server error occurred.",
        },
    },
)
def get_health(request: Request) -> HealthResponse:
    """Return service identity, version, status, and an RFC 3339 timestamp."""

    settings: Settings = request.app.state.settings
    return HealthResponse(
        service=settings.service_name,
        version=settings.app_version,
        status="ok",
        timestamp=datetime.now(timezone.utc),
    )


@compatibility_router.get(
    "/",
    response_model=RootResponse,
    summary="Report service metadata",
)
def get_root() -> RootResponse:
    """Retain the original root endpoint contract."""

    return RootResponse(
        project="Solana Sentinel",
        status="operational",
        message="Threat intelligence engine is running.",
    )


@compatibility_router.get(
    "/health",
    response_model=LegacyHealthResponse,
    summary="Report compatibility health status",
)
def get_legacy_health() -> LegacyHealthResponse:
    """Retain the original unversioned health endpoint contract."""

    return LegacyHealthResponse(status="healthy")
