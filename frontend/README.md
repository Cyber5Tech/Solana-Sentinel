# Solana Sentinel Frontend

This Next.js 16 and React 19 application is the operator interface for Solana
Sentinel. It presents Watchtower observations, detection evaluations, alert
lifecycle records, watchlists, Token Due Diligence reports and other normalized
evidence from the FastAPI backend.

The browser does not call FastAPI or provider APIs directly. Next.js server-side
proxy routes authenticate the operator session, add the server-only backend
bearer token and forward approved requests to FastAPI. Provider credentials and
the backend bearer token must remain on the server.

## Workspace Routes

- `/` - operational overview with live service and recent-activity summaries
- `/watchtower` - deterministic detection workflow
- `/onchain-scanner` - CoinGecko Onchain market and pool observations
- `/mint-inspector` - direct Solana mint/account inspection
- `/holder-intelligence` - partial holder sample and owner aggregation
- `/sentinel` - token due diligence and evidence investigation
- `/alerts` - persistent alert queue, evidence and lifecycle management
- `/investigations` - immutable Sentinel report history
- `/threat-intelligence` - historical provider-attributed intelligence
- `/watchlists` - persistent watchlists and monitoring controls
- `/settings` - sanitized runtime capability review
- `/demo` - guided public workflow

The four Watchtower analysis routes share the last valid mint entered in the
browser session. A mint can also be supplied with `?mint=<address>`. Opening an
alert detail uses `?alert_id=<id>`, a detection source uses
`?evaluation_id=<id>`, and a prior report uses `?investigation_id=<id>`.

Solana Mainnet Beta is the only supported runtime network. The frontend does not
offer network switching, submits `mainnet-beta` for active due-diligence
requests and labels legacy Devnet, Testnet or custom records as unsupported
historical data.

## Prerequisites

- Node.js 20.9 or newer
- npm
- A running Solana Sentinel FastAPI backend

Run the commands below from `frontend/`.

## Local Development

```powershell
npm ci
Copy-Item .env.example .env.local
npm run dev
```

Open `http://localhost:3000`. Local authentication preserves the loopback
development workflow only when the frontend is accessed through `localhost`,
`127.0.0.1` or `::1`.

## Checks and Production Build

```powershell
npm run test:security
npm run lint
npx tsc --noEmit
npm run build
npm run start
```

`npm run start` requires a completed production build and the production
environment configuration.

## Railway

The frontend Railway service uses:

```text
Root Directory: /frontend
Config File: /frontend/railway.toml
Build Command: npm ci && npm run build
Start Command: npm run start -- --hostname 0.0.0.0 --port $PORT
Healthcheck Path: /api/backend/health
Replicas: 1
```

The backend must be private and in the same Railway project environment.
Configure `BACKEND_API_URL` with the backend private domain and port. Do not
create a public backend domain or call FastAPI directly from browser code.

For production, use `SENTINEL_AUTH_MODE=required`, an exact HTTPS
`APP_ORIGIN`, `SENTINEL_SESSION_COOKIE_SECURE=true`, a strong
`SENTINEL_SESSION_SECRET`, and the matching backend-only
`BACKEND_API_TOKEN`. See the root README for the complete Railway variable,
volume, backup and timeout checklist.

## Environment Configuration

Copy [`frontend/.env.example`](./.env.example) to the ignored
`frontend/.env.local` file and provide server-side values locally. The current
frontend settings are:

- `BACKEND_API_URL`
- `SENTINEL_AUTH_MODE`
- `PUBLIC_DEMO_MODE`
- `BACKEND_API_TOKEN`
- `SENTINEL_SESSION_SECRET`
- `APP_ORIGIN`
- `SENTINEL_SESSION_COOKIE_SECURE`
- `HOLDER_ANALYSIS_PROXY_TIMEOUT_MS`

Never rename a secret to use the `NEXT_PUBLIC_*` prefix because those variables
are included in browser output. Public deployments must use
`SENTINEL_AUTH_MODE=required`, the exact HTTPS public origin in `APP_ORIGIN`,
`SENTINEL_SESSION_COOKIE_SECURE=true`, strong independently generated secrets
and the matching `BACKEND_API_TOKEN` configured on FastAPI. Production
configuration fails closed when authentication secrets are missing, weak or set
to local-bypass mode.

`PUBLIC_DEMO_MODE` defaults to `false`. When enabled with
`SENTINEL_AUTH_MODE=required`, the unlock screen is skipped for anonymous
visitors. The Next.js proxy still adds the server-only backend token and signs
the Railway-provided client IP before forwarding an allowlisted demo request.
Settings and Watchlists remain operator-only, and anonymous provider/AI traffic
uses stricter backend limits.

The guided demo uses Mainnet Beta USDC mint
`EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v`. Its mint inspection, holder
analysis and Watchtower detection actions submit that same mint to the
corresponding Next.js proxy bodies. Detection retrieves CoinGecko market context
internally, avoiding a redundant fourth provider action. One shared provider
lock disables all three actions while any request is in progress, and
rate-limit errors distinguish public-demo capacity limits from upstream
provider limits.

The current backend session registry, rate limiter and SQLite architecture
require one backend process and one backend instance. Do not deploy multiple
backend workers or replicas without adding shared session, rate-limit and
database coordination.

See the [root README](../README.md) and [security policy](../SECURITY.md) for
complete backend setup, authentication, timeout and deployment requirements.
