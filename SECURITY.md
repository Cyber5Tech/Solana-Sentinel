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
