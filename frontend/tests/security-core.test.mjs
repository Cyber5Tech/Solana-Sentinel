import assert from "node:assert/strict";
import test from "node:test";

import {
  buildServerBackendHeaders,
  createSessionCookie,
  evaluateProxyAccess,
  getPublicDemoMode,
  isLocalFrontendBypass,
  isPublicDemoApiRequest,
  PUBLIC_DEMO_IP_HEADER,
  PUBLIC_DEMO_SIGNATURE_HEADER,
  SESSION_HEADER_NAME,
  validateFrontendSecurityConfig,
  verifySessionCookie,
} from "../src/lib/server/security-core.mjs";

const token = "t".repeat(40);
const secret = "s".repeat(40);
const origin = "https://sentinel.example";
const publicDemoEnv = {
  NODE_ENV: "production",
  SENTINEL_AUTH_MODE: "required",
  PUBLIC_DEMO_MODE: "true",
  BACKEND_API_TOKEN: token,
  SENTINEL_SESSION_SECRET: secret,
  APP_ORIGIN: origin,
  SENTINEL_SESSION_COOKIE_SECURE: "true",
};

test("production configuration fails closed", () => {
  assert.throws(
    () =>
      validateFrontendSecurityConfig(
        { SENTINEL_AUTH_MODE: "local" },
        { productionServer: true },
      ),
    /requires SENTINEL_AUTH_MODE=required/,
  );
  assert.throws(
    () =>
      validateFrontendSecurityConfig(
        {
          SENTINEL_AUTH_MODE: "required",
          BACKEND_API_TOKEN: "short",
          SENTINEL_SESSION_SECRET: secret,
          APP_ORIGIN: origin,
        },
        { productionServer: true },
      ),
    /at least 32/,
  );
  assert.throws(
    () =>
      validateFrontendSecurityConfig(
        {
          SENTINEL_AUTH_MODE: "required",
          BACKEND_API_TOKEN: token,
          SENTINEL_SESSION_SECRET: secret,
          APP_ORIGIN: "http://sentinel.example",
        },
        { productionServer: true },
      ),
    /must use HTTPS/,
  );
  assert.throws(
    () =>
      validateFrontendSecurityConfig({
        SENTINEL_AUTH_MODE: "local",
        PUBLIC_DEMO_MODE: "true",
      }),
    /requires SENTINEL_AUTH_MODE=required/,
  );
  assert.throws(
    () =>
      validateFrontendSecurityConfig({
        ...publicDemoEnv,
        PUBLIC_DEMO_MODE: "yes",
      }),
    /must be true or false/,
  );
});

test("local bypass is restricted to loopback hosts", () => {
  const env = { NODE_ENV: "development", SENTINEL_AUTH_MODE: "local" };
  assert.equal(isLocalFrontendBypass(env, "127.0.0.1"), true);
  assert.equal(isLocalFrontendBypass(env, "localhost"), true);
  assert.equal(isLocalFrontendBypass(env, "192.168.1.20"), false);
});

test("session cookie rejects tampering and expiry", async () => {
  const now = Date.now();
  const cookie = await createSessionCookie(
    "session-id",
    new Date(now + 60_000).toISOString(),
    secret,
  );
  assert.equal((await verifySessionCookie(cookie, secret, now))?.sessionId, "session-id");
  const tamperedCookie = cookie.replace(
    "session-id",
    "tampered-session-id",
  );
  assert.equal(
    await verifySessionCookie(tamperedCookie, secret, now),
    null,
  );
  assert.equal(
    await verifySessionCookie(cookie, secret, now + 61_000),
    null,
  );
});

test("proxy access requires session and same-origin mutation", async () => {
  const env = {
    NODE_ENV: "production",
    SENTINEL_AUTH_MODE: "required",
    BACKEND_API_TOKEN: token,
    SENTINEL_SESSION_SECRET: secret,
    APP_ORIGIN: origin,
  };
  const cookie = await createSessionCookie(
    "session-id",
    new Date(Date.now() + 60_000).toISOString(),
    secret,
  );
  const headers = new Headers({ Authorization: "Bearer browser-supplied" });

  const missing = await evaluateProxyAccess({
    env,
    method: "GET",
    pathname: "/api/backend/watchtower/scan",
    cookieHeader: null,
    origin: null,
    incomingHeaders: headers,
  });
  assert.equal(missing.allowed, false);
  assert.equal(missing.status, 401);

  const crossOrigin = await evaluateProxyAccess({
    env,
    method: "POST",
    pathname: "/api/backend/watchtower/scan",
    cookieHeader: `sentinel_operator_session=${cookie}`,
    origin: "https://attacker.example",
    incomingHeaders: headers,
  });
  assert.equal(crossOrigin.allowed, false);
  assert.equal(crossOrigin.status, 403);

  const allowed = await evaluateProxyAccess({
    env,
    method: "POST",
    pathname: "/api/backend/watchtower/scan",
    cookieHeader: `sentinel_operator_session=${cookie}`,
    origin,
    incomingHeaders: headers,
  });
  assert.equal(allowed.allowed, true);
  assert.equal(allowed.sessionId, "session-id");
  assert.equal(allowed.headers?.has("authorization"), false);
});

test("health remains public and backend headers replace browser authorization", async () => {
  const env = {
    NODE_ENV: "production",
    SENTINEL_AUTH_MODE: "required",
    BACKEND_API_TOKEN: token,
    SENTINEL_SESSION_SECRET: secret,
    APP_ORIGIN: origin,
  };
  const health = await evaluateProxyAccess({
    env,
    method: "GET",
    pathname: "/api/backend/health",
    cookieHeader: null,
    origin: null,
    incomingHeaders: new Headers({ Authorization: "browser-token" }),
  });
  assert.equal(health.allowed, true);
  assert.equal(health.headers?.has("authorization"), false);

  const headers = buildServerBackendHeaders({
    existing: new Headers({
      Authorization: "Bearer browser-token",
      [SESSION_HEADER_NAME]: "forged-session",
    }),
    mode: "required",
    backendApiToken: token,
    sessionId: "server-session",
  });
  assert.equal(headers.get("authorization"), `Bearer ${token}`);
  assert.equal(headers.get(SESSION_HEADER_NAME), "server-session");

  const serviceOnly = buildServerBackendHeaders({
    existing: new Headers({ Authorization: "browser-token" }),
    mode: "required",
    backendApiToken: token,
    requireSession: false,
  });
  assert.equal(serviceOnly.get("authorization"), `Bearer ${token}`);
  assert.equal(serviceOnly.has(SESSION_HEADER_NAME), false);
});

test("public demo allows only the explicit route allowlist", async () => {
  assert.equal(getPublicDemoMode({ PUBLIC_DEMO_MODE: "true" }), true);
  assert.equal(getPublicDemoMode({}), false);
  assert.equal(
    isPublicDemoApiRequest(
      "GET",
      "/api/backend/system/capabilities",
    ),
    true,
  );
  assert.equal(
    isPublicDemoApiRequest(
      "POST",
      "/api/backend/sentinel/due-diligence",
    ),
    true,
  );
  assert.equal(
    isPublicDemoApiRequest(
      "PATCH",
      "/api/backend/watchtower/alerts/id/status",
    ),
    false,
  );
  assert.equal(
    isPublicDemoApiRequest("GET", "/api/backend/watchlists"),
    false,
  );
  assert.equal(
    isPublicDemoApiRequest("POST", "/api/backend/watchtower/scan"),
    false,
  );

  const headers = new Headers({
    "x-real-ip": "198.51.100.10",
    "x-forwarded-for": "203.0.113.99",
    Authorization: "Bearer browser-token",
    [SESSION_HEADER_NAME]: "forged-session",
    [PUBLIC_DEMO_IP_HEADER]: "203.0.113.99",
    [PUBLIC_DEMO_SIGNATURE_HEADER]: "forged-signature",
  });
  const access = await evaluateProxyAccess({
    env: publicDemoEnv,
    method: "GET",
    pathname: "/api/backend/system/capabilities",
    cookieHeader: null,
    origin: null,
    incomingHeaders: headers,
  });
  assert.equal(access.allowed, true);
  assert.equal(access.publicDemo, true);
  assert.equal(access.sessionId, null);
  assert.equal(access.headers?.get("authorization"), null);
  assert.equal(access.headers?.get("x-real-ip"), null);
  assert.equal(access.headers?.get("x-forwarded-for"), null);
  assert.equal(
    access.headers?.get(PUBLIC_DEMO_IP_HEADER),
    "198.51.100.10",
  );
  assert.ok(access.headers?.get(PUBLIC_DEMO_SIGNATURE_HEADER));
});

test("public demo blocks unsafe calls and missing trusted client IP", async () => {
  const missingIp = await evaluateProxyAccess({
    env: publicDemoEnv,
    method: "GET",
    pathname: "/api/backend/system/capabilities",
    cookieHeader: null,
    origin: null,
    incomingHeaders: new Headers({
      "x-forwarded-for": "198.51.100.10",
    }),
  });
  assert.equal(missingIp.allowed, false);
  assert.equal(missingIp.status, 403);

  const admin = await evaluateProxyAccess({
    env: publicDemoEnv,
    method: "GET",
    pathname: "/api/backend/watchlists",
    cookieHeader: null,
    origin: null,
    incomingHeaders: new Headers({ "x-real-ip": "198.51.100.10" }),
  });
  assert.equal(admin.allowed, false);
  assert.equal(admin.status, 403);

  const standaloneMarketScan = await evaluateProxyAccess({
    env: publicDemoEnv,
    method: "POST",
    pathname: "/api/backend/watchtower/scan",
    cookieHeader: null,
    origin: null,
    incomingHeaders: new Headers({ "x-real-ip": "198.51.100.10" }),
  });
  assert.equal(standaloneMarketScan.allowed, false);
  assert.equal(standaloneMarketScan.status, 403);

  const crossOrigin = await evaluateProxyAccess({
    env: publicDemoEnv,
    method: "POST",
    pathname: "/api/backend/watchtower/scan",
    cookieHeader: null,
    origin: "https://attacker.example",
    incomingHeaders: new Headers({ "x-real-ip": "198.51.100.10" }),
  });
  assert.equal(crossOrigin.allowed, false);
  assert.equal(crossOrigin.status, 403);
});

test("public demo backend headers carry service auth and signed principal", () => {
  const headers = buildServerBackendHeaders({
    existing: new Headers({
      Authorization: "Bearer browser-token",
      "x-real-ip": "198.51.100.10",
      [PUBLIC_DEMO_IP_HEADER]: "203.0.113.99",
      [PUBLIC_DEMO_SIGNATURE_HEADER]: "forged",
    }),
    mode: "required",
    backendApiToken: token,
    sessionId: undefined,
    requireSession: false,
    publicDemo: true,
    publicDemoIp: "198.51.100.10",
    publicDemoSignature: "signed",
  });
  assert.equal(headers.get("authorization"), `Bearer ${token}`);
  assert.equal(headers.has(SESSION_HEADER_NAME), false);
  assert.equal(headers.get("x-real-ip"), null);
  assert.equal(headers.get(PUBLIC_DEMO_IP_HEADER), "198.51.100.10");
  assert.equal(headers.get(PUBLIC_DEMO_SIGNATURE_HEADER), "signed");
});
