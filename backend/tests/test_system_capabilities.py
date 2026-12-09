import tempfile
from pathlib import Path
from unittest import IsolatedAsyncioTestCase

import httpx

from config import Settings
from main import create_app
from storage import AlertRepository
from storage.database import SCHEMA_VERSION


async def get_capabilities(application) -> httpx.Response:
    transport = httpx.ASGITransport(app=application)
    async with httpx.AsyncClient(
        transport=transport,
        base_url="http://testserver",
    ) as client:
        return await client.get("/api/v1/system/capabilities")


class SystemCapabilitiesTests(IsolatedAsyncioTestCase):
    def setUp(self) -> None:
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.database_path = (
            Path(self.temporary_directory.name)
            / "private-database-path-value.db"
        )

    def tearDown(self) -> None:
        self.temporary_directory.cleanup()

    def create_test_app(self, settings: Settings):
        repository = AlertRepository(self.database_path)
        return create_app(settings, alert_repository=repository)

    async def test_reports_configured_capabilities_and_sanitized_values(
        self,
    ) -> None:
        application = self.create_test_app(
            Settings(
                _env_file=None,
                service_name="sentinel-test-service",
                app_version="9.8.7",
                app_env="test",
                solana_network="devnet",
                solana_rpc_url=(
                    "https://rpc-user:rpc-password@"
                    "solana-devnet.g.alchemy.com/"
                    "rpc-path-secret/v2?api-key=query-secret"
                ),
                solana_rpc_timeout_seconds=30,
                solana_rpc_max_attempts=3,
                solana_rpc_retry_base_seconds=0.7,
                solana_rpc_retry_max_seconds=4.5,
                ai_provider="deepseek",
                deepseek_model="deepseek-flash",
                deepseek_api_key="ai-key-secret",
                coingecko_api_key="coingecko-key-secret",
                goplus_enabled=True,
                goplus_api_key="goplus-key-secret",
                goplus_app_secret="goplus-app-secret",
                goplus_api_base_url="https://api.gopluslabs.io",
                database_path=self.database_path,
            )
        )

        response = await get_capabilities(application)

        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(
            payload["application"],
            {
                "service": "sentinel-test-service",
                "version": "9.8.7",
                "environment": "test",
            },
        )
        self.assertEqual(payload["rpc"]["network"], "devnet")
        self.assertEqual(
            payload["rpc"]["host"],
            "solana-devnet.g.alchemy.com",
        )
        self.assertEqual(payload["rpc"]["timeout_seconds"], 30)
        self.assertEqual(payload["rpc"]["max_attempts"], 3)
        self.assertEqual(payload["rpc"]["retry_base_seconds"], 0.7)
        self.assertEqual(payload["rpc"]["retry_max_seconds"], 4.5)
        self.assertEqual(payload["ai"]["provider"], "deepseek")
        self.assertEqual(payload["ai"]["model"], "deepseek-flash")
        self.assertTrue(payload["ai"]["credentials_configured"])
        self.assertTrue(payload["capabilities"]["token_due_diligence"])
        self.assertTrue(
            payload["coingecko"]["credentials_configured"]
        )
        self.assertTrue(payload["goplus"]["enabled"])
        self.assertTrue(payload["goplus"]["credentials_configured"])
        self.assertEqual(
            payload["goplus"]["authentication_mode"],
            "app_credentials",
        )
        self.assertEqual(
            payload["goplus"]["host"],
            "api.gopluslabs.io",
        )
        self.assertEqual(
            payload["goplus"]["supported_subject_types"],
            ["mint", "wallet"],
        )
        self.assertTrue(
            payload["capabilities"]["external_threat_intelligence"]
        )
        self.assertEqual(payload["database"]["type"], "sqlite")
        self.assertEqual(payload["database"]["status"], "available")
        self.assertEqual(
            payload["database"]["schema_version"],
            SCHEMA_VERSION,
        )

        raw_response = response.text
        for sensitive_value in (
            "rpc-user",
            "rpc-password",
            "rpc-path-secret",
            "query-secret",
            "ai-key-secret",
            "coingecko-key-secret",
            "goplus-key-secret",
            "goplus-app-secret",
            "private-database-path-value",
            self.temporary_directory.name,
        ):
            self.assertNotIn(sensitive_value, raw_response)

    async def test_reports_missing_optional_credentials(self) -> None:
        application = self.create_test_app(
            Settings(
                _env_file=None,
                solana_network="custom",
                solana_rpc_url="https://custom-rpc.example/devnet",
                deepseek_api_key=None,
                coingecko_api_key=None,
                goplus_enabled=False,
                goplus_api_key=None,
                goplus_app_secret=None,
                goplus_access_token=None,
                database_path=self.database_path,
            )
        )

        response = await get_capabilities(application)

        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertFalse(payload["ai"]["credentials_configured"])
        self.assertFalse(
            payload["coingecko"]["credentials_configured"]
        )
        self.assertFalse(payload["goplus"]["enabled"])
        self.assertFalse(payload["goplus"]["credentials_configured"])
        self.assertEqual(
            payload["goplus"]["authentication_mode"],
            "unconfigured",
        )
        self.assertFalse(payload["capabilities"]["sentinel_investigation"])
        self.assertFalse(payload["capabilities"]["token_due_diligence"])
        self.assertFalse(
            payload["capabilities"]["token_market_scanning"]
        )
        self.assertTrue(payload["capabilities"]["mint_inspection"])
        self.assertTrue(payload["capabilities"]["holder_analysis"])
        self.assertTrue(
            payload["capabilities"]["deterministic_detection"]
        )
        self.assertTrue(payload["capabilities"]["watchlist_management"])
        self.assertFalse(
            payload["capabilities"]["external_threat_intelligence"]
        )

    async def test_capabilities_endpoint_is_in_openapi_schema(self) -> None:
        application = self.create_test_app(
            Settings(
                _env_file=None,
                database_path=self.database_path,
            )
        )

        paths = application.openapi()["paths"]

        self.assertIn("/api/v1/system/capabilities", paths)
        operation = paths["/api/v1/system/capabilities"]["get"]
        self.assertEqual(
            operation["responses"]["200"]["content"]["application/json"][
                "schema"
            ]["$ref"],
            "#/components/schemas/SystemCapabilitiesResponse",
        )
