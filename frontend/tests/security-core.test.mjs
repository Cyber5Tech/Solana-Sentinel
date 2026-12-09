import assert from "node:assert/strict";
import test from "node:test";

import {
  buildServerBackendHeaders,
  createSessionCookie,
  evaluateProxyAccess,
  isLocalFrontendBypass,
  SESSION_HEADER_NAME,
  validateFrontendSecurityConfig,
  verifySessionCookie,
} from "../src/lib/server/security-core.mjs";

const token = "t".repeat(40);
const secret = "s".repeat(40);
const origin = "https://sentinel.example";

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
  assert.equal(
    await verifySessionCookie(cookie.replace(/.$/, "x"), secret, now),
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
