import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI

from api.errors import register_exception_handlers
from api.router import api_router, compatibility_router
from config import Settings, get_settings
from logging_config import configure_logging
from security import ConcurrencyLimiter, RateLimiter, SecurityMiddleware, SessionStore
from storage import AlertRepository
from storage.due_diligence_repository import DueDiligenceRepository
from storage.intelligence_repository import IntelligenceRepository
from storage.investigation_repository import InvestigationRepository
from storage.watchlist_repository import WatchlistRepository
from watchlists.locks import ScanLockRegistry
from watchlists.monitoring import WatchlistMonitor
from watchlists.service import WatchlistService

logger = logging.getLogger(__name__)


def create_app(
    settings: Settings | None = None,
    alert_repository: AlertRepository | None = None,
) -> FastAPI:
    """Build and configure the Solana Sentinel FastAPI application."""

    app_settings = settings or get_settings()
    configure_logging(app_settings.log_level)

    @asynccontextmanager
    async def lifespan(application: FastAPI):
        await application.state.watchlist_monitor.start()
        try:
            yield
        finally:
            await application.state.watchlist_monitor.stop()

    application = FastAPI(
        title=app_settings.app_name,
        description="Autonomous blockchain threat intelligence platform",
        version=app_settings.app_version,
        lifespan=lifespan,
        docs_url="/docs" if app_settings.api_docs_enabled else None,
        redoc_url=None,
        openapi_url="/openapi.json" if app_settings.api_docs_enabled else None,
    )
    application.state.settings = app_settings
    application.state.session_store = SessionStore(
        ttl_seconds=app_settings.session_ttl_seconds,
    )
    application.state.rate_limiter = RateLimiter()
    application.state.ai_concurrency = ConcurrencyLimiter(
        app_settings.maximum_concurrent_ai_requests,
    )
    application.state.provider_concurrency = ConcurrencyLimiter(
        app_settings.maximum_concurrent_provider_requests,
    )
    application.state.public_demo_ai_concurrency = ConcurrencyLimiter(
        app_settings.public_demo_max_concurrent_ai_requests,
    )
    application.state.public_demo_provider_concurrency = ConcurrencyLimiter(
        app_settings.public_demo_max_concurrent_provider_requests,
    )
    application.state.alert_repository = (
        alert_repository or AlertRepository(app_settings.database_path)
    )
    application.state.investigation_repository = InvestigationRepository(
        application.state.alert_repository.database
    )
    application.state.intelligence_repository = IntelligenceRepository(
        application.state.alert_repository.database
    )
    application.state.due_diligence_repository = DueDiligenceRepository(
        application.state.alert_repository.database
    )
    application.state.watchlist_repository = WatchlistRepository(
        application.state.alert_repository.database
    )
    application.state.watchlist_scan_locks = ScanLockRegistry()
    application.state.watchlist_service = WatchlistService(
        app_settings,
        application.state.watchlist_repository,
        application.state.alert_repository,
        scan_locks=application.state.watchlist_scan_locks,
    )
    application.state.watchlist_monitor = WatchlistMonitor(
        app_settings,
        application.state.watchlist_service,
        application.state.watchlist_scan_locks,
    )

    application.add_middleware(
        SecurityMiddleware,
        settings=app_settings,
        sessions=application.state.session_store,
        rate_limiter=application.state.rate_limiter,
        ai_concurrency=application.state.ai_concurrency,
        provider_concurrency=application.state.provider_concurrency,
        public_demo_ai_concurrency=(
            application.state.public_demo_ai_concurrency
        ),
        public_demo_provider_concurrency=(
            application.state.public_demo_provider_concurrency
        ),
    )
    register_exception_handlers(application)
    application.include_router(api_router)
    application.include_router(compatibility_router)

    logger.info(
        "Configured %s version %s in %s",
        app_settings.app_name,
        app_settings.app_version,
        app_settings.app_env,
    )
    return application


app = create_app()
