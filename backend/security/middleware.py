import base64
import hashlib
import hmac
import ipaddress
import math
import secrets
from typing import Callable

from fastapi import Request
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse, Response

from config import Settings

from .concurrency import ConcurrencyLimiter
from .rate_limit import RateLimiter
from .sessions import SessionStore

PUBLIC_HEALTH_PATHS = {
    "/api/v1/health",
    "/health",
}
SERVICE_ONLY_PATHS = {
    "/api/v1/auth/login",
}
SESSION_HEADER = "x-operator-session"
PUBLIC_DEMO_IP_HEADER = "x-sentinel-public-demo-ip"
PUBLIC_DEMO_SIGNATURE_HEADER = "x-sentinel-public-demo-signature"
PUBLIC_DEMO_PRINCIPAL_PAYLOAD = "sentinel-public-demo:v1:"
BODY_METHODS = {"POST", "PUT", "PATCH", "DELETE"}
AI_PATHS = {
    "/api/v1/sentinel/investigate",
    "/api/v1/sentinel/due-diligence",
}
PUBLIC_DEMO_GET_PATHS = {
    "/api/v1/system/capabilities",
    "/api/v1/demo/summary",
}
PUBLIC_DEMO_GET_PREFIXES = (
    "/api/v1/threat-intelligence/history",
    "/api/v1/watchtower/alerts",
    "/api/v1/watchtower/evaluations",
    "/api/v1/sentinel/investigations",
    "/api/v1/sentinel/due-diligence",
)
PUBLIC_DEMO_POST_PATHS = {
    "/api/v1/watchtower/inspect-mint",
    "/api/v1/watchtower/holders",
    "/api/v1/watchtower/detect",
    "/api/v1/sentinel/investigate",
    "/api/v1/sentinel/due-diligence",
}


class SecurityMiddleware(BaseHTTPMiddleware):
    """Apply request limits, service auth, operator sessions, and rate limits."""

    def __init__(
        self,
        app,
        *,
        settings: Settings,
        sessions: SessionStore,
        rate_limiter: RateLimiter,
        ai_concurrency: ConcurrencyLimiter,
        provider_concurrency: ConcurrencyLimiter,
        public_demo_ai_concurrency: ConcurrencyLimiter,
        public_demo_provider_concurrency: ConcurrencyLimiter,
    ) -> None:
        super().__init__(app)
        self.settings = settings
        self.sessions = sessions
        self.rate_limiter = rate_limiter
        self.ai_concurrency = ai_concurrency
        self.provider_concurrency = provider_concurrency
        self.public_demo_ai_concurrency = public_demo_ai_concurrency
        self.public_demo_provider_concurrency = (
            public_demo_provider_concurrency
        )
        self.trusted_proxies = _parse_networks(settings.trusted_proxy_cidrs)

    async def dispatch(self, request: Request, call_next: Callable):
        path = request.url.path

        body_error = _validate_request_body(request, self.settings)
        if body_error is not None:
            return body_error

        client_ip = self._client_ip(request)
        if path in PUBLIC_HEALTH_PATHS:
            limited = self._enforce_rate_limit(
                key=f"health:{client_ip}",
                limit=self.settings.rate_limit_health_per_minute,
                window_seconds=60,
            )
            if limited is not None:
                return limited
            return _secure_response(await call_next(request))

        local_access = (
            self.settings.api_auth_mode == "local"
            and self.settings.app_env.strip().lower() != "production"
            and _is_loopback(request.client.host if request.client else None)
        )
        if self.settings.api_auth_mode == "local" and not local_access:
            return _unauthorized("Authentication is required.")

        if not local_access:
            token = _bearer_token(request)
            expected = _secret_value(self.settings.backend_api_token)
            if (
                token is None
                or expected is None
                or not secrets.compare_digest(token, expected)
            ):
                return _unauthorized("A valid backend token is required.")

        if path in SERVICE_ONLY_PATHS:
            limited = self._enforce_rate_limit(
                key=f"login:{client_ip}",
                limit=self.settings.rate_limit_login_attempts,
                window_seconds=self.settings.rate_limit_login_window_seconds,
            )
            if limited is not None:
                return limited
            return _secure_response(await call_next(request))

        session_id = request.headers.get(SESSION_HEADER)
        if session_id is not None and len(session_id) > 256:
            return _unauthorized("A valid operator session is required.")
        session_record = None
        public_demo = False
        public_demo_ip = None
        if not local_access:
            if session_id is not None:
                session_record = self.sessions.validate(session_id)
                if session_record is None:
                    return _unauthorized(
                        "A valid operator session is required."
                    )
            elif self.settings.public_demo_mode:
                if not _is_public_demo_route(request.method, path):
                    return _forbidden(
                        "This operation is not available in public demo mode."
                    )
                public_demo_ip = _verify_public_demo_principal(
                    request,
                    _secret_value(self.settings.backend_api_token),
                )
                if public_demo_ip is None:
                    return _unauthorized(
                        "A valid public-demo principal is required."
                    )
                public_demo = True
            else:
                return _unauthorized("A valid operator session is required.")

        request.state.operator_session_id = session_id
        request.state.operator_session = session_record
        request.state.public_demo = public_demo
        request.state.public_demo_client_ip = public_demo_ip

        route_class = _route_class(request.method, path)
        principal = (
            "public-demo:"
            + hashlib.sha256(public_demo_ip.encode("utf-8")).hexdigest()
            if public_demo_ip
            else hashlib.sha256(session_id.encode("utf-8")).hexdigest()
            if session_id
            else client_ip
        )
        limited = self._enforce_route_limit(
            route_class,
            principal,
            public_demo=public_demo,
        )
        if limited is not None:
            return limited

        acquired_ai = False
        acquired_provider = False
        if route_class == "ai":
            limiter = (
                self.public_demo_ai_concurrency
                if public_demo
                else self.ai_concurrency
            )
            acquired_ai = await limiter.try_acquire()
            if not acquired_ai:
                return _rate_limited(5)
        elif route_class == "provider":
            limiter = (
                self.public_demo_provider_concurrency
                if public_demo
                else self.provider_concurrency
            )
            acquired_provider = await limiter.try_acquire()
            if not acquired_provider:
                return _rate_limited(5)

        try:
            return _secure_response(await call_next(request))
        finally:
            if acquired_ai:
                await limiter.release()
            if acquired_provider:
                await limiter.release()

    def _enforce_route_limit(
        self,
        route_class: str,
        principal: str,
        *,
        public_demo: bool,
    ) -> Response | None:
        if route_class == "ai":
            return self._enforce_rate_limit(
                key=f"ai:{principal}",
                limit=(
                    self.settings.public_demo_rate_limit_ai_per_hour
                    if public_demo
                    else self.settings.rate_limit_ai_per_hour
                ),
                window_seconds=3_600,
            )
        if route_class == "provider":
            return self._enforce_rate_limit(
                key=f"provider:{principal}",
                limit=(
                    self.settings.public_demo_rate_limit_provider_per_minute
                    if public_demo
                    else self.settings.rate_limit_provider_per_minute
                ),
                window_seconds=60,
            )
        if route_class in {"write", "session"}:
            return self._enforce_rate_limit(
                key=f"write:{principal}",
                limit=self.settings.rate_limit_write_per_minute,
                window_seconds=60,
            )
        return self._enforce_rate_limit(
            key=f"read:{principal}",
            limit=(
                self.settings.public_demo_rate_limit_read_per_minute
                if public_demo
                else self.settings.rate_limit_read_per_minute
            ),
            window_seconds=60,
        )

    def _enforce_rate_limit(
        self,
        *,
        key: str,
        limit: int,
        window_seconds: int,
    ) -> Response | None:
        if not self.settings.rate_limit_enabled:
            return None
        decision = self.rate_limiter.check(
            key=key,
            limit=limit,
            window_seconds=window_seconds,
        )
        if decision.allowed:
            return None
        return _rate_limited(decision.retry_after_seconds)

    def _client_ip(self, request: Request) -> str:
        peer = request.client.host if request.client else "unknown"
        if not self.trusted_proxies or not _is_trusted(peer, self.trusted_proxies):
            return peer

        forwarded = request.headers.get("x-forwarded-for")
        if not forwarded:
            return peer

        candidates: list[str] = []
        for value in forwarded.split(","):
            stripped = value.strip()
            try:
                candidates.append(str(ipaddress.ip_address(stripped)))
            except ValueError:
                return peer

        for candidate in reversed(candidates):
            if not _is_trusted(candidate, self.trusted_proxies):
                return candidate
        return candidates[0] if candidates else peer


def _is_public_demo_route(method: str, path: str) -> bool:
    normalized_method = method.upper()
    normalized_path = path.rstrip("/") or "/"
    if normalized_method == "GET":
        return normalized_path in PUBLIC_DEMO_GET_PATHS or any(
            normalized_path == prefix or normalized_path.startswith(f"{prefix}/")
            for prefix in PUBLIC_DEMO_GET_PREFIXES
        )
    if normalized_method == "POST":
        return normalized_path in PUBLIC_DEMO_POST_PATHS
    return False


def _verify_public_demo_principal(
    request: Request,
    backend_token: str | None,
) -> str | None:
    if not backend_token:
        return None
    client_ip = (request.headers.get(PUBLIC_DEMO_IP_HEADER) or "").strip()
    supplied_signature = (
        request.headers.get(PUBLIC_DEMO_SIGNATURE_HEADER) or ""
    ).strip()
    if not client_ip or not supplied_signature:
        return None
    try:
        canonical_ip = str(ipaddress.ip_address(client_ip))
    except ValueError:
        return None
    payload = f"{PUBLIC_DEMO_PRINCIPAL_PAYLOAD}{client_ip}"
    digest = hmac.new(
        backend_token.encode("utf-8"),
        payload.encode("utf-8"),
        hashlib.sha256,
    ).digest()
    expected_signature = (
        base64.urlsafe_b64encode(digest).rstrip(b"=").decode("ascii")
    )
    if not secrets.compare_digest(supplied_signature, expected_signature):
        return None
    return canonical_ip


def _route_class(method: str, path: str) -> str:
    if path.startswith("/api/v1/auth/"):
        return "session"
    if method == "POST" and path in AI_PATHS:
        return "ai"
    if method == "POST" and (
        path in {
            "/api/v1/watchtower/detect",
            "/api/v1/watchtower/holders",
            "/api/v1/watchtower/inspect-mint",
            "/api/v1/watchtower/scan",
        }
        or path.endswith("/scan")
    ):
        return "provider"
    if method in {"POST", "PUT", "PATCH", "DELETE"}:
        return "write"
    return "read"


def _validate_request_body(request: Request, settings: Settings) -> Response | None:
    if request.method not in BODY_METHODS:
        return None
    raw_length = request.headers.get("content-length")
    if raw_length is None:
        if request.headers.get("transfer-encoding"):
            return JSONResponse(
                status_code=411,
                content={"detail": "Content-Length is required."},
            )
        return None
    try:
        length = int(raw_length)
    except ValueError:
        return JSONResponse(
            status_code=400,
            content={"detail": "Content-Length is invalid."},
        )
    if length < 0:
        return JSONResponse(
            status_code=400,
            content={"detail": "Content-Length is invalid."},
        )
    if length > settings.max_request_body_bytes:
        return JSONResponse(
            status_code=413,
            content={"detail": "Request body is too large."},
        )
    if length == 0:
        return None

    content_type = request.headers.get("content-type", "").lower()
    if "application/json" not in content_type:
        return JSONResponse(
            status_code=415,
            content={"detail": "Content-Type must be application/json."},
        )
    return None


def _bearer_token(request: Request) -> str | None:
    value = request.headers.get("authorization")
    if not value or len(value) > 512:
        return None
    scheme, separator, token = value.partition(" ")
    if separator != " " or scheme.lower() != "bearer" or not token:
        return None
    return token.strip() or None


def _secret_value(value) -> str | None:
    if value is None:
        return None
    getter = getattr(value, "get_secret_value", None)
    return getter() if callable(getter) else str(value)


def _parse_networks(value: str):
    networks = []
    for item in value.split(","):
        stripped = item.strip()
        if not stripped:
            continue
        try:
            networks.append(ipaddress.ip_network(stripped, strict=False))
        except ValueError:
            continue
    return tuple(networks)


def _is_trusted(value: str, networks) -> bool:
    try:
        address = ipaddress.ip_address(value)
    except ValueError:
        return False
    return any(address in network for network in networks)


def _is_loopback(value: str | None) -> bool:
    if not value:
        return False
    try:
        return ipaddress.ip_address(value).is_loopback
    except ValueError:
        return value == "testclient"


def _unauthorized(detail: str) -> JSONResponse:
    return JSONResponse(
        status_code=401,
        content={"detail": detail},
        headers={"WWW-Authenticate": "Bearer"},
    )


def _forbidden(detail: str) -> JSONResponse:
    return JSONResponse(
        status_code=403,
        content={"detail": detail},
    )


def _rate_limited(retry_after_seconds: int) -> JSONResponse:
    retry_after = max(int(math.ceil(retry_after_seconds)), 1)
    return JSONResponse(
        status_code=429,
        content={
            "detail": "Application rate limit exceeded. Try again later.",
            "code": "application_rate_limited",
        },
        headers={"Retry-After": str(retry_after)},
    )


def _secure_response(response: Response) -> Response:
    response.headers.setdefault("Cache-Control", "no-store")
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    return response
