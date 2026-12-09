import logging
from datetime import datetime, timezone
from unittest import IsolatedAsyncioTestCase

import httpx

from config import Settings
from main import app, create_app


async def get(
    path: str,
    application=app,
    *,
    raise_app_exceptions: bool = True,
) -> httpx.Response:
    transport = httpx.ASGITransport(
        app=application,
        raise_app_exceptions=raise_app_exceptions,
    )
    async with httpx.AsyncClient(
        transport=transport,
        base_url="http://testserver",
    ) as client:
        return await client.get(path)


class HealthEndpointTests(IsolatedAsyncioTestCase):
    async def test_versioned_health_endpoint(self) -> None:
        response = await get("/api/v1/health")

        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload["service"], "solana-sentinel-api")
        self.assertEqual(payload["version"], "0.1.0")
        self.assertEqual(payload["status"], "ok")

        timestamp = datetime.fromisoformat(
            payload["timestamp"].replace("Z", "+00:00")
        )
        self.assertEqual(timestamp.utcoffset(), timezone.utc.utcoffset(timestamp))

    async def test_root_compatibility_endpoint(self) -> None:
        response = await get("/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json(),
            {
                "project": "Solana Sentinel",
                "status": "operational",
                "message": "Threat intelligence engine is running.",
            },
        )

    async def test_legacy_health_compatibility_endpoint(self) -> None:
        response = await get("/health")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"status": "healthy"})


class ErrorHandlingTests(IsolatedAsyncioTestCase):
    async def test_unhandled_errors_return_safe_json(self) -> None:
        root_logger = logging.getLogger()
        previous_level = root_logger.level
        try:
            error_app = create_app(Settings(log_level="CRITICAL"))

            @error_app.get("/test/unhandled-error")
            def raise_test_error() -> None:
                raise RuntimeError("internal detail that must not be exposed")

            response = await get(
                "/test/unhandled-error",
                error_app,
                raise_app_exceptions=False,
            )

            self.assertEqual(response.status_code, 500)
            self.assertEqual(
                response.json(),
                {"detail": "Internal server error"},
            )
        finally:
            root_logger.setLevel(previous_level)
