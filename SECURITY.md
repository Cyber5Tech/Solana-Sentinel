# Security Policy

## Reporting a Vulnerability

The project owner must configure a private vulnerability-reporting channel
before public release. Use GitHub Security Advisories for the public repository
when enabled, or another private channel configured by the owner. Do not include
credentials, exploit details or sensitive evidence in a public issue.

No security email address or private reporting contact is currently defined in
this repository. That reporting channel is a public-release prerequisite.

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

GoPlus must remain disabled until its authentication flow is independently
verified. Automated watchlist monitoring must remain disabled unless its
targets, network assignments and polling configuration have been reviewed and
monitoring is deliberately enabled.

## Single-Instance Architecture

The current SQLite, in-memory session registry and in-memory rate-limiter design
requires one backend process and one backend instance. Do not enable multiple
workers or replicas without first replacing these process-local controls with
shared persistence and coordination.
