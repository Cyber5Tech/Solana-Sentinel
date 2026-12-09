import asyncio
import re
import tempfile
from pathlib import Path
from typing import Any
from unittest import IsolatedAsyncioTestCase, TestCase

import httpx
from fastapi import FastAPI, HTTPException
from pydantic import ValidationError

from api.sentinel import get_investigation_service
from config import Settings
from main import create_app
from security import ConcurrencyLimiter, RateLimiter, SecurityMiddleware, SessionStore
from security.middleware import _route_class

TOKEN = "t" * 40
ACCESS_KEY = "a" * 40
SESSION_HEADER = "x-operator-session"


def required_settings(**overrides: Any) -> Settings:
    values = {
        "_env_file": None,
        "app_env": "test",
        "api_auth_mode": "required",
        "backend_api_token": TOKEN,
        "sentinel_access_key": ACCESS_KEY,
        "rate_limit_enabled": True,
        "api_docs_enabled": False,
    }
    values.update(overrides)
    return Settings(**values)


class SecurityConfigTests(TestCase):
    def test_production_configuration_fails_closed(self) -> None:
        with self.assertRaises(ValidationError):
            Settings(
                _env_file=None,
                app_env="production",
                api_auth_mode="local",
                backend_api_token=TOKEN,
                sentinel_access_key=ACCESS_KEY,
                api_docs_enabled=False,
            )

        with self.assertRaises(ValidationError):
            Settings(
                _env_file=None,
                app_env="production",
                api_auth_mode="required",
                backend_api_token="weak",
                sentinel_access_key=ACCESS_KEY,
                api_docs_enabled=False,
            )

        with self.assertRaises(ValidationError):
            Settings(
                _env_file=None,
                app_env="production",
                api_auth_mode="required",
                backend_api_token=TOKEN,
                sentinel_access_key=ACCESS_KEY,
                api_docs_enabled=True,
            )

    def test_session_store_expires_and_revokes(self) -> None:
        store = SessionStore(ttl_seconds=60)
        session_id, _ = store.create()
        self.assertIsNotNone(store.validate(session_id))
        self.assertTrue(store.revoke(session_id))
        self.assertIsNone(store.validate(session_id))

        expired_store = SessionStore(ttl_seconds=0)
        expired_id, _ = expired_store.create()
        self.assertIsNone(expired_store.validate(expired_id))

    def test_production_disables_api_documentation(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            application = create_app(
                Settings(
                    _env_file=None,
                    app_env="production",
                    api_auth_mode="required",
                    backend_api_token=TOKEN,
                    sentinel_access_key=ACCESS_KEY,
                    api_docs_enabled=False,
                    database_path=Path(directory) / "production.db",
                )
            )
        self.assertIsNone(application.docs_url)
        self.assertIsNone(application.openapi_url)

    def test_route_classes_cover_expensive_and_mutating_endpoints(self) -> None:
        self.assertEqual(
            _route_class("POST", "/api/v1/sentinel/due-diligence"),
            "ai",
        )
        self.assertEqual(
            _route_class("POST", "/api/v1/threat-intelligence/lookup"),
            "provider",
        )
        self.assertEqual(
            _route_class("POST", "/api/v1/watchlists"),
            "write",
        )
        self.assertEqual(
            _route_class("PATCH", "/api/v1/watchtower/alerts/x/status"),
            "write",
        )
        self.assertEqual(
            _route_class("GET", "/api/v1/watchtower/alerts"),
            "read",
        )


class BackendAuthenticationTests(IsolatedAsyncioTestCase):
    async def asyncSetUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.settings = required_settings(
            database_path=Path(self.temp_dir.name) / "security.db",
        )
        self.application = create_app(self.settings)
        self.transport = httpx.ASGITransport(app=self.application)
        self.client = httpx.AsyncClient(
            transport=self.transport,
            base_url="http://testserver",
        )

    async def asyncTearDown(self) -> None:
        await self.client.aclose()
        self.temp_dir.cleanup()

    async def login(self) -> tuple[str, str]:
        response = await self.client.post(
            "/api/v1/auth/login",
            headers={"Authorization": f"Bearer {TOKEN}"},
            json={"access_key": ACCESS_KEY},
        )
        self.assertEqual(response.status_code, 200, response.text)
        payload = response.json()
        return payload["session_id"], payload["expires_at"]

    async def test_health_is_public_and_other_routes_require_tokens(self) -> None:
        for path in ("/api/v1/health", "/health"):
            response = await self.client.get(path)
            self.assertEqual(response.status_code, 200)

        missing = await self.client.get("/api/v1/system/capabilities")
        self.assertEqual(missing.status_code, 401)
        self.assertEqual(missing.headers["www-authenticate"], "Bearer")
        self.assertEqual((await self.client.get("/")).status_code, 401)

        invalid = await self.client.get(
            "/api/v1/system/capabilities",
            headers={"Authorization": "Bearer invalid"},
        )
        self.assertEqual(invalid.status_code, 401)
        login_without_service_token = await self.client.post(
            "/api/v1/auth/login",
            json={"access_key": ACCESS_KEY},
        )
        self.assertEqual(login_without_service_token.status_code, 401)

        session_id, _ = await self.login()
        missing_session = await self.client.get(
            "/api/v1/system/capabilities",
            headers={"Authorization": f"Bearer {TOKEN}"},
        )
        self.assertEqual(missing_session.status_code, 401)

        authorized = await self.client.get(
            "/api/v1/system/capabilities",
            headers={
                "Authorization": f"Bearer {TOKEN}",
                SESSION_HEADER: session_id,
            },
        )
        self.assertEqual(authorized.status_code, 200)

    async def test_all_non_health_openapi_operations_require_auth(self) -> None:
        schema = self.application.openapi()
        public = {"/api/v1/health", "/health"}
        for path, operations in schema["paths"].items():
            if path in public:
                continue
            concrete_path = re.sub(r"\{[^}]+\}", "x", path)
            for method in operations:
                if method.lower() not in {"get", "post", "patch", "delete", "put"}:
                    continue
                response = await self.client.request(method.upper(), concrete_path)
                self.assertEqual(
                    response.status_code,
                    401,
                    f"{method.upper()} {path} was not protected",
                )

    async def test_logout_revokes_copied_session_cookie(self) -> None:
        session_id, _ = await self.login()
        headers = {
            "Authorization": f"Bearer {TOKEN}",
            SESSION_HEADER: session_id,
        }
        self.assertEqual(
            (await self.client.get("/api/v1/system/capabilities", headers=headers)).status_code,
            200,
        )
        logout = await self.client.post("/api/v1/auth/logout", headers=headers)
        self.assertEqual(logout.status_code, 204)

        # Reuse the copied session value after logout.
        rejected = await self.client.get(
            "/api/v1/system/capabilities",
            headers=headers,
        )
        self.assertEqual(rejected.status_code, 401)

    async def test_login_rate_limit(self) -> None:
        self.settings.rate_limit_login_attempts = 2
        for _ in range(2):
            response = await self.client.post(
                "/api/v1/auth/login",
                headers={"Authorization": f"Bearer {TOKEN}"},
                json={"access_key": "wrong-key"},
            )
            self.assertEqual(response.status_code, 401)
        limited = await self.client.post(
            "/api/v1/auth/login",
            headers={"Authorization": f"Bearer {TOKEN}"},
            json={"access_key": ACCESS_KEY},
        )
        self.assertEqual(limited.status_code, 429)
        self.assertIn("retry-after", limited.headers)

    async def test_route_rate_limit(self) -> None:
        self.settings.rate_limit_read_per_minute = 1
        session_id, _ = await self.login()
        headers = {
            "Authorization": f"Bearer {TOKEN}",
            SESSION_HEADER: session_id,
        }
        first = await self.client.get("/api/v1/system/capabilities", headers=headers)
        second = await self.client.get("/api/v1/system/capabilities", headers=headers)
        self.assertEqual(first.status_code, 200)
        self.assertEqual(second.status_code, 429)

    async def test_oversized_request_body_is_rejected(self) -> None:
        body = b'{"payload":"' + b"x" * 20_000 + b'"}'
        response = await self.client.post(
            "/api/v1/sentinel/investigate",
            content=body,
            headers={
                "Authorization": f"Bearer {TOKEN}",
                "Content-Type": "application/json",
            },
        )
        self.assertEqual(response.status_code, 413)

    async def test_ai_concurrency_is_limited(self) -> None:
        entered = asyncio.Event()
        release = asyncio.Event()

        class SlowInvestigationService:
            async def investigate(self, payload):
                entered.set()
                await release.wait()
                raise HTTPException(status_code=500, detail="test stop")

        self.application.dependency_overrides[get_investigation_service] = (
            lambda: SlowInvestigationService()
        )
        session_id, _ = await self.login()
        headers = {
            "Authorization": f"Bearer {TOKEN}",
            SESSION_HEADER: session_id,
        }

        first = asyncio.create_task(
            self.client.post(
                "/api/v1/sentinel/investigate",
                headers=headers,
                json={"alert_id": "a" * 32},
            )
        )
        await asyncio.wait_for(entered.wait(), timeout=2)
        second = await self.client.post(
            "/api/v1/sentinel/investigate",
            headers=headers,
            json={"alert_id": "b" * 32},
        )
        self.assertEqual(second.status_code, 429)
        release.set()
        await first


class ProxyTrustTests(IsolatedAsyncioTestCase):
    async def test_forwarded_ip_is_ignored_unless_proxy_is_trusted(self) -> None:
        app = FastAPI()

        @app.get("/health")
        def health():
            return {"status": "ok"}

        settings = Settings(
            _env_file=None,
            app_env="test",
            api_auth_mode="local",
            rate_limit_health_per_minute=1,
            trusted_proxy_cidrs="",
        )
        app.add_middleware(
            SecurityMiddleware,
            settings=settings,
            sessions=SessionStore(ttl_seconds=60),
            rate_limiter=RateLimiter(),
            ai_concurrency=ConcurrencyLimiter(1),
            provider_concurrency=ConcurrencyLimiter(2),
        )
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(
                app=app,
                client=("203.0.113.10", 1234),
            ),
            base_url="http://testserver",
        ) as client:
            first = await client.get(
                "/health",
                headers={"X-Forwarded-For": "198.51.100.1"},
            )
            second = await client.get(
                "/health",
                headers={"X-Forwarded-For": "198.51.100.2"},
            )
        self.assertEqual(first.status_code, 200)
        self.assertEqual(second.status_code, 429)

    async def test_forwarded_ip_is_accepted_from_configured_proxy(self) -> None:
        app = FastAPI()

        @app.get("/health")
        def health():
            return {"status": "ok"}

        settings = Settings(
            _env_file=None,
            app_env="test",
            api_auth_mode="local",
            rate_limit_health_per_minute=1,
            trusted_proxy_cidrs="127.0.0.1/32",
        )
        app.add_middleware(
            SecurityMiddleware,
            settings=settings,
            sessions=SessionStore(ttl_seconds=60),
            rate_limiter=RateLimiter(),
            ai_concurrency=ConcurrencyLimiter(1),
            provider_concurrency=ConcurrencyLimiter(2),
        )
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(
                app=app,
                client=("127.0.0.1", 1234),
            ),
            base_url="http://testserver",
        ) as client:
            first = await client.get(
                "/health",
                headers={"X-Forwarded-For": "198.51.100.1"},
            )
            second = await client.get(
                "/health",
                headers={"X-Forwarded-For": "198.51.100.2"},
            )
        self.assertEqual(first.status_code, 200)
        self.assertEqual(second.status_code, 200)
