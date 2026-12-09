export const SESSION_COOKIE_NAME = "sentinel_operator_session";
export const SESSION_HEADER_NAME = "x-operator-session";
export const MIN_SECRET_LENGTH = 32;
export const MAX_REQUEST_BODY_BYTES = 16_384;

const SESSION_VERSION = "v1";

export function getAuthMode(env = process.env) {
  const value = (env.SENTINEL_AUTH_MODE ?? "local").trim().toLowerCase();
  if (value !== "local" && value !== "required") {
    throw new Error("SENTINEL_AUTH_MODE must be local or required.");
  }
  return value;
}

export function isLocalFrontendBypass(env = process.env, hostname = "") {
  return (
    env.NODE_ENV !== "production" &&
    getAuthMode(env) === "local" &&
    ["localhost", "127.0.0.1", "::1", "[::1]"].includes(
      hostname.trim().toLowerCase(),
    )
  );
}

export function validateFrontendSecurityConfig(
  env = process.env,
  { productionServer = false } = {},
) {
  const mode = getAuthMode(env);

  if (productionServer && mode !== "required") {
    throw new Error(
      "Production Next.js startup requires SENTINEL_AUTH_MODE=required.",
    );
  }

  if (mode !== "required") {
    return { mode };
  }

  const requiredSecrets = {
    BACKEND_API_TOKEN: env.BACKEND_API_TOKEN?.trim() ?? "",
    SENTINEL_SESSION_SECRET: env.SENTINEL_SESSION_SECRET?.trim() ?? "",
  };
  const missing = Object.entries(requiredSecrets)
    .filter(([, value]) => value.length < MIN_SECRET_LENGTH)
    .map(([name]) => name);
  if (missing.length > 0) {
    throw new Error(
      `Authentication secrets must contain at least ${MIN_SECRET_LENGTH} characters: ${missing.join(", ")}.`,
    );
  }
  if (
    requiredSecrets.BACKEND_API_TOKEN ===
    requiredSecrets.SENTINEL_SESSION_SECRET
  ) {
    throw new Error(
      "BACKEND_API_TOKEN and SENTINEL_SESSION_SECRET must be distinct.",
    );
  }

  const configuredOrigin = env.APP_ORIGIN?.trim() ?? "";
  let origin;
  try {
    origin = new URL(configuredOrigin);
  } catch {
    throw new Error("APP_ORIGIN must be a valid absolute URL.");
  }
  if (
    (origin.protocol !== "http:" && origin.protocol !== "https:") ||
    origin.origin !== configuredOrigin.replace(/\/$/, "")
  ) {
    throw new Error("APP_ORIGIN must be an exact HTTP(S) origin.");
  }
  if (productionServer && origin.protocol !== "https:") {
    throw new Error("Production APP_ORIGIN must use HTTPS.");
  }
  if (env.SENTINEL_SESSION_COOKIE_SECURE === "false" && productionServer) {
    throw new Error(
      "SENTINEL_SESSION_COOKIE_SECURE must not be false in production.",
    );
  }

  return {
    mode,
    backendApiToken: requiredSecrets.BACKEND_API_TOKEN,
    sessionSecret: requiredSecrets.SENTINEL_SESSION_SECRET,
    appOrigin: origin.origin,
    secureCookie:
      productionServer ||
      env.SENTINEL_SESSION_COOKIE_SECURE?.trim().toLowerCase() !== "false",
  };
}

export async function createSessionCookie(
  sessionId,
  expiresAt,
  secret,
) {
  const expiresMs = new Date(expiresAt).getTime();
  if (!sessionId || !Number.isFinite(expiresMs)) {
    throw new Error("Session data is invalid.");
  }
  const payload = `${SESSION_VERSION}.${expiresMs}.${sessionId}`;
  const signature = await sign(payload, secret);
  return `${payload}.${signature}`;
}

export async function verifySessionCookie(value, secret, nowMs = Date.now()) {
  if (!value || !secret) return null;
  const parts = value.split(".");
  if (parts.length !== 4 || parts[0] !== SESSION_VERSION) return null;
  const [, expiresText, sessionId, signature] = parts;
  const expiresMs = Number(expiresText);
  if (!Number.isFinite(expiresMs) || expiresMs <= nowMs || !sessionId) {
    return null;
  }
  const payload = `${SESSION_VERSION}.${expiresText}.${sessionId}`;
  const valid = await verify(payload, signature, secret);
  return valid ? { sessionId, expiresAt: new Date(expiresMs) } : null;
}

export function sessionCookieOptions({ secure, maxAgeSeconds }) {
  return {
    httpOnly: true,
    secure,
    sameSite: "strict",
    path: "/",
    maxAge: maxAgeSeconds,
  };
}

export function stripSensitiveProxyHeaders(input) {
  const headers = new Headers(input);
  headers.delete("authorization");
  headers.delete(SESSION_HEADER_NAME);
  headers.delete("cookie");
  return headers;
}

export function buildServerBackendHeaders({
  existing,
  mode,
  backendApiToken,
  sessionId,
  requireSession = true,
}) {
  const headers = stripSensitiveProxyHeaders(existing);
  if (mode === "required") {
    if (!backendApiToken) {
      throw new Error("BACKEND_API_TOKEN is not configured.");
    }
    if (requireSession && !sessionId) {
      throw new Error("Operator session is unavailable.");
    }
    headers.set("Authorization", `Bearer ${backendApiToken}`);
    if (sessionId) {
      headers.set(SESSION_HEADER_NAME, sessionId);
    }
  }
  return headers;
}

export async function evaluateProxyAccess({
  env = process.env,
  method,
  pathname,
  cookieHeader,
  origin,
  incomingHeaders,
  hostname,
  nowMs = Date.now(),
}) {
  const mode = getAuthMode(env);
  const headers = stripSensitiveProxyHeaders(incomingHeaders ?? new Headers());
  if (pathname === "/api/backend/health") {
    return { allowed: true, headers, sessionId: null, mode };
  }
  if (isLocalFrontendBypass(env, hostname)) {
    return { allowed: true, headers, sessionId: null, mode };
  }

  const config = validateFrontendSecurityConfig(env);
  if (
    ["POST", "PUT", "PATCH", "DELETE"].includes(method.toUpperCase()) &&
    origin !== config.appOrigin
  ) {
    return {
      allowed: false,
      status: 403,
      error: "Cross-origin state-changing request rejected.",
    };
  }

  const cookieValue = parseCookie(cookieHeader, SESSION_COOKIE_NAME);
  const session = await verifySessionCookie(
    cookieValue,
    config.sessionSecret,
    nowMs,
  );
  if (!session) {
    return {
      allowed: false,
      status: 401,
      error: "A valid operator session is required.",
    };
  }
  return { allowed: true, headers, sessionId: session.sessionId, mode };
}

export function parseCookie(cookieHeader, name) {
  if (!cookieHeader) return null;
  for (const part of cookieHeader.split(";")) {
    const [rawName, ...rest] = part.trim().split("=");
    if (rawName === name) {
      return decodeURIComponent(rest.join("="));
    }
  }
  return null;
}

async function sign(value, secret) {
  if (!secret || secret.length < MIN_SECRET_LENGTH) {
    throw new Error("Session signing secret is missing or too weak.");
  }
  const key = await importKey(secret);
  const signature = await crypto.subtle.sign(
    "HMAC",
    key,
    new TextEncoder().encode(value),
  );
  return bytesToBase64Url(new Uint8Array(signature));
}

async function verify(value, signature, secret) {
  if (!signature || !secret || secret.length < MIN_SECRET_LENGTH) return false;
  try {
    const key = await importKey(secret);
    return await crypto.subtle.verify(
      "HMAC",
      key,
      base64UrlToBytes(signature),
      new TextEncoder().encode(value),
    );
  } catch {
    return false;
  }
}

function importKey(secret) {
  return crypto.subtle.importKey(
    "raw",
    new TextEncoder().encode(secret),
    { name: "HMAC", hash: "SHA-256" },
    false,
    ["sign", "verify"],
  );
}

function bytesToBase64Url(bytes) {
  let binary = "";
  for (const byte of bytes) binary += String.fromCharCode(byte);
  return btoa(binary)
    .replaceAll("+", "-")
    .replaceAll("/", "_")
    .replaceAll("=", "");
}

function base64UrlToBytes(value) {
  const padded = value.replaceAll("-", "+").replaceAll("_", "/").padEnd(
    Math.ceil(value.length / 4) * 4,
    "=",
  );
  const binary = atob(padded);
  return Uint8Array.from(binary, (character) => character.charCodeAt(0));
}
