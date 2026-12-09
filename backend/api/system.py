from urllib.parse import urlsplit

from fastapi import APIRouter, Request

from api.schemas import ErrorResponse, SystemCapabilitiesResponse
from config import Settings
from storage.database import SCHEMA_VERSION

router = APIRouter(prefix="/system", tags=["system"])


@router.get(
    "/capabilities",
    response_model=SystemCapabilitiesResponse,
    summary="Report sanitized runtime capabilities",
    responses={
        500: {
            "model": ErrorResponse,
            "description": "Runtime capabilities could not be read.",
        },
    },
)
def get_capabilities(request: Request) -> SystemCapabilitiesResponse:
    """Return environment-managed capability state without sensitive values."""

    settings: Settings = request.app.state.settings
    rpc_host = urlsplit(settings.solana_rpc_url).hostname
    ai_configured = bool(settings.deepseek_api_key)
    coingecko_configured = bool(settings.coingecko_api_key)
    goplus_authentication_mode = settings.goplus_authentication_mode
    goplus_configured = goplus_authentication_mode != "unconfigured"
    goplus_available = settings.goplus_enabled and goplus_configured

    return SystemCapabilitiesResponse(
        application={
            "service": settings.service_name,
            "version": settings.app_version,
            "environment": settings.app_env,
        },
        rpc={
            "network": settings.solana_network,
            "host": rpc_host or "unknown",
            "timeout_seconds": settings.solana_rpc_timeout_seconds,
            "max_attempts": settings.solana_rpc_max_attempts,
            "retry_base_seconds": settings.solana_rpc_retry_base_seconds,
            "retry_max_seconds": settings.solana_rpc_retry_max_seconds,
        },
        ai={
            "provider": settings.ai_provider,
            "model": settings.deepseek_model,
            "credentials_configured": ai_configured,
            "timeout_seconds": settings.ai_timeout_seconds,
            "max_output_tokens": settings.ai_max_output_tokens,
        },
        coingecko={
            "credentials_configured": coingecko_configured,
            "timeout_seconds": settings.coingecko_timeout_seconds,
        },
        goplus={
            "enabled": settings.goplus_enabled,
            "credentials_configured": goplus_configured,
            "authentication_mode": goplus_authentication_mode,
            "host": urlsplit(settings.goplus_api_base_url).hostname
            or "unknown",
            "timeout_seconds": settings.goplus_timeout_seconds,
            "max_attempts": settings.goplus_max_attempts,
            "supported_subject_types": ["mint", "wallet"],
        },
        database={
            "type": "sqlite",
            "status": "available",
            "schema_version": SCHEMA_VERSION,
        },
        capabilities={
            "mint_inspection": True,
            "holder_analysis": True,
            "deterministic_detection": True,
            "token_market_scanning": coingecko_configured,
            "persistent_alerts": True,
            "sentinel_investigation": ai_configured,
            "token_due_diligence": ai_configured,
            "investigation_history": True,
            "watchlist_management": True,
            "external_threat_intelligence": goplus_available,
        },
    )
