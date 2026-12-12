# Security Policy

## Reporting a Vulnerability

Report suspected vulnerabilities privately through
[GitHub Private Vulnerability Reporting](https://github.com/Cyber5Tech/Solana-Sentinel/security/advisories/new).

Use the private reporting form rather than opening a public issue. Do not include
credentials, exploit details or sensitive evidence in a public issue.

## Sensitive Configuration

Never publish API keys, Solana RPC credentials, provider access tokens, session
secrets, private keys, seed phrases or wallet keypair files. Keep provider and
authentication credentials in server-side environment variables or a hosting
secret manager. Never expose server credentials through `NEXT_PUBLIC_*`
variables, browser responses, logs or source maps.

## Production Requirements

Public deployments must use the documented production authentication
configuration on both the Next.js and FastAPI sides. Use HTTPS, the exact public
`APP_ORIGIN`, secure session cookies and independently generated secrets.
Production must fail closed when required authentication settings are missing,
weak or left in local-bypass mode.

For the two-service Railway deployment, expose only the frontend publicly. The
FastAPI service must remain reachable through Railway private networking, and
the frontend must use the server-only `BACKEND_API_URL`. Attach the backend
volume at `/data`, keep one backend replica and one Uvicorn worker, and enable
volume backups with a tested restore procedure.

Solana Mainnet Beta is the only supported runtime network. Do not configure a
Devnet or Testnet RPC endpoint or attempt to override `SOLANA_NETWORK`.
Historical records from unsupported networks may remain readable, but they must
be treated as historical and must not be scanned or merged into Mainnet
evidence.

`PUBLIC_DEMO_MODE` is disabled by default and must be enabled on both services
for anonymous hackathon access. The private `BACKEND_API_TOKEN` remains
mandatory. The Next.js server strips browser-supplied proxy and identity
headers, derives the visitor IP only from Railway's `X-Real-IP`, and signs a
fixed anonymous principal before forwarding the request. FastAPI verifies the
signature and never accepts arbitrary session IDs, `X-Forwarded-For` values or
client-defined principals.

Public-demo access is restricted to an explicit route allowlist with separate
read, provider-scan and AI limits. Watchlist management, monitoring
configuration, alert lifecycle mutations, Settings and API documentation remain
operator-only. Use a dedicated demo database and Railway volume; do not expose
an operator database containing private reports or watchlists anonymously.
Application-level rate limits and upstream provider limits are reported
separately, and repeated submissions should remain disabled while a provider
request is in progress.

Token-security provider integrations are not active. The Threat Intelligence
workspace is read only and exposes only historical stored observations. Do not
add credentials to frontend code, query strings, logs or public configuration.
Automated watchlist monitoring must remain disabled unless its targets, network
assignments and polling configuration have been reviewed and monitoring is
deliberately enabled.

## Single-Instance Architecture

The current SQLite, in-memory session registry and in-memory rate-limiter design
requires one backend process and one backend instance. Do not enable multiple
workers or replicas without first replacing these process-local controls with
shared persistence and coordination.
