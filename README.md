# Solana Sentinel

**WHERE SOC MEETS BLOCKCHAIN.**

Solana Sentinel is a Solana Mainnet Beta-only, read-only security intelligence
platform that applies Security Operations Centre principles to on-chain
evidence. It separates what was observed on-chain from deterministic rule
outcomes, supplementary market context and AI-assisted interpretation.

The platform is organized around two major engines and a supporting evidence
pipeline:

- **Watchtower** collects read-only mint, authority, holder-sample and market
  evidence.
- **Deterministic Detection** evaluates versioned rules against that evidence
  and records explicit clear, alert or insufficient-data outcomes.
- **Sentinel** builds bounded evidence packets and uses DeepSeek only to produce
  citation-validated, evidence-grounded analysis. It does not issue automatic
  safe or malicious verdicts.

The repository provides a Next.js interface, a private FastAPI backend, SQLite
persistence for alerts, evaluations, watchlists and investigation history,
CoinGecko and GeckoTerminal-attributed market context, and a controlled public
demo mode.

## Live Demo

**Try Solana Sentinel:** <https://frontend-public-demo.up.railway.app/>

The public demo is a read-only Mainnet Beta experience. Visitors can inspect a
mint, request a partial holder sample and run deterministic detection without
connecting a wallet, signing a message, submitting a transaction or exposing
the operator access key. Sentinel investigation reports can be reviewed from
stored evidence without starting an AI request automatically.

The live demo is rate-limited and does not expose operator-only configuration,
watchlist management, monitoring controls or alert lifecycle mutations.

## Product Screenshots

### Overview dashboard

![Solana Sentinel overview dashboard showing Mainnet Beta system posture, persistent alerts and evaluation context](./docs/media/dashboard.png)

*Operational overview with sanitized provider configuration, recent alerts and
explicit separation between configured services and verified health.*

### Watchtower detection

![Solana Sentinel Watchtower showing deterministic rule outcomes for the Mainnet Beta USDC mint](./docs/media/watchtower.png)

*A read-only USDC detection run showing complete, partial and insufficient-data
evidence alongside deterministic rule outcomes. Findings are observations, not
token verdicts.*

### Sentinel investigation

![Solana Sentinel showing a stored, citation-bound USDC due-diligence report with coverage limitations](./docs/media/sentinel-investigation.png)

*A stored Sentinel due-diligence report. The report labels partial coverage,
confidence, evidence references and limitations instead of producing an
automatic safe or malicious verdict.*

## Quick Start: Try Your First Scan

The guided walkthrough uses the official Solana Mainnet USDC mint:

```text
EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v
```

1. Open the [live public demo](https://frontend-public-demo.up.railway.app/demo).
   The walkthrough is preconfigured with the USDC mint above.
2. On **Mint inspection**, select **Inspect Mainnet Beta mint** to read the mint
   account, token program, decimals, supply and mint/freeze authority state.
   **Analyze largest holders** returns the RPC-provided largest-account sample;
   this is deliberately partial and is not a complete holder census.
3. On **Watchtower**, select **Run detection now** to collect current evidence
   and evaluate the versioned deterministic rules. Detection performs its
   CoinGecko market scan internally.
4. Review the resulting clear, alert and insufficient-data outcomes. A stored
   result can be reopened with **Load stored result** without making another
   provider request.
5. Continue to **Sentinel** to review stored investigation references. Starting
   a due-diligence run is an explicit action and consumes the public-demo AI
   allowance.

No wallet connection is requested. Solana Sentinel cannot sign messages, submit
transactions, execute trades or perform automated incident response.

## Demo Video

> **Public demo video placeholder**
>
> A verified public video URL will be linked here after the hosted walkthrough
> is published. No unverified video URL is embedded in this README.

## Architecture

![Solana Sentinel architecture diagram showing read-only Solana RPC evidence, CoinGecko market context, deterministic detection, SQLite persistence, Sentinel validation and DeepSeek interpretation](./docs/media/architecture.png)

Solana Mainnet Beta state is read through a server-side Solana RPC/Alchemy
configuration. Watchtower normalizes mint, authority, holder-sample and market
observations into attributable security evidence. The deterministic Detection
Engine evaluates versioned rules over on-chain and supplementary CoinGecko
market evidence, then stores evaluations and alerts in SQLite.

Sentinel builds a bounded evidence packet from stored and normalized evidence
before calling DeepSeek. The model receives no direct chain or market tool
access, must cite supplied evidence IDs, and is constrained to a closed response
schema. AI-generated analysis remains separate from verified observations and
deterministic findings.

| Area | Technology | Responsibility |
| --- | --- | --- |
| `frontend/` | Next.js, TypeScript, Tailwind CSS | Operator workspace, public-demo interface and server-side API proxies |
| `backend/` | Python, FastAPI | API and application services |
| `backend/watchtower/` | Python | Token, holder, and mint evidence collection |
| `backend/watchlists/` | Python | Persistent monitoring management and on-demand scan orchestration |
| `backend/sentinel/` | Python | Evidence selection, provider adapters, prompt boundaries and validated AI-assisted investigations |
| `backend/threat_intelligence/` | Python | Provider-neutral historical intelligence schemas and storage errors |
| `backend/detection/` | Python | Deterministic threat detection rules |
| `backend/security/` | Python | Authentication, session revocation, rate limiting and request-safety controls |
| `backend/storage/` | Python, SQLite | Persistent evaluations, alerts, investigations, watchlists and monitoring history |
| `backend/demo/` | Python | Read-only guided demo aggregation |
| `backend/api/` | Python | API endpoints and request models |

The maintained backend packages provide the current Watchtower, detection,
storage, external-intelligence, security and Sentinel service paths. The
frontend and backend deploy separately: the Next.js server authenticates to the
private FastAPI service, while browser clients never receive backend,
CoinGecko, Solana RPC or DeepSeek credentials.

## Repository Layout

```text
Solana-Sentinel/
|-- backend/
|   |-- api/
|   |-- demo/
|   |-- detection/
|   |-- security/
|   |-- sentinel/
|   |-- storage/
|   |-- tests/
|   |-- threat_intelligence/
|   |-- watchtower/
|   |-- watchlists/
|   |-- .env.example
|   |-- .gitignore
|   |-- config.py
|   |-- main.py
|   `-- requirements.txt
|-- frontend/
|   |-- src/app/api/backend/health/
|   |-- src/app/
|   |-- src/components/
|   |-- src/lib/api/
|   |-- src/proxy.ts
|   |-- tests/
|   |-- .env.example
|   |-- .gitignore
|   |-- package.json
|   `-- package-lock.json
|-- docs/
|   `-- media/
|       |-- architecture.png
|       |-- dashboard.png
|       |-- sentinel-investigation.png
|       `-- watchtower.png
|-- .agents/
|-- .gitignore
|-- AGENTS.md
|-- LICENSE
|-- SECURITY.md
|-- THIRD_PARTY_NOTICES.md
|-- skills-lock.json
`-- README.md
```

Generated dependencies, virtual environments, Python bytecode, Next.js build
output, logs, local databases, credential files, and editor-specific files are
ignored. The tracked `.env.example` files contain safe local defaults and blank
credential fields; copy them to `backend/.env` and `frontend/.env.local` for
local development.

## Solana Network

Solana Mainnet Beta is the only supported runtime network. The backend rejects
unsupported `SOLANA_NETWORK` overrides and RPC hosts that identify themselves as
Devnet or Testnet. The frontend does not provide a network selector and reports
the configured capability as Mainnet Beta after a successful backend check.

```dotenv
SOLANA_NETWORK=mainnet-beta
SOLANA_RPC_URL=https://solana-mainnet.g.alchemy.com/v2/YOUR_ALCHEMY_API_KEY
```

Use a dedicated server-side credential. The capability endpoint reports only the
configured network and sanitized hostname, never credentials or query values.

Existing alerts, evaluations, snapshots, investigations, reports and watchlist
targets retain their original network metadata and remain readable. Historical
records from an unsupported network are labelled as historical and are not
scanned, rewritten or treated as Mainnet evidence. No fallback RPC is selected.

## Prerequisites

- Node.js 20.9 or newer
- npm
- Python 3.11 or later with an isolated virtual environment

## Backend Setup

From the repository root:

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
python -m uvicorn main:app --reload --host 127.0.0.1 --port 8000
```

The supplied example defaults to Mainnet Beta and includes placeholder RPC
credentials. Replace `YOUR_ALCHEMY_API_KEY` locally before starting RPC-backed
workflows. Automated monitoring defaults to disabled.

On macOS or Linux, activate the environment with:

```bash
source .venv/bin/activate
```

The API is available at `http://127.0.0.1:8000`.

### Runtime and Persistence

`DATABASE_PATH` must point to a persistent, writable SQLite path. An ephemeral
filesystem loses alerts, evaluations, watchlists and reports when the process or
host is replaced, so public deployments must mount durable storage and include a
backup and recovery procedure.

The current SQLite, in-memory session registry, rate limiter and scheduler locks
require one backend process and one backend instance. Do not run multiple
Uvicorn/Gunicorn workers or backend replicas under this architecture.

### API Endpoints

| Method | Path | Purpose |
| --- | --- | --- |
| `GET` | `/api/v1/health` | Versioned service health response |
| `POST` | `/api/v1/auth/login` | Create a short-lived operator session |
| `GET` | `/api/v1/auth/session` | Validate the active operator session |
| `POST` | `/api/v1/auth/logout` | Revoke the active operator session |
| `POST` | `/api/v1/watchtower/scan` | Scan a Solana token mint through CoinGecko Onchain |
| `POST` | `/api/v1/watchtower/inspect-mint` | Inspect confirmed SPL Token or Token-2022 mint state |
| `POST` | `/api/v1/watchtower/holders` | Analyze largest token accounts and owner aggregation |
| `POST` | `/api/v1/watchtower/detect` | Evaluate deterministic evidence-backed detection rules |
| `GET` | `/api/v1/watchtower/alerts` | List persistent alerts with status, network, and rule filters |
| `GET` | `/api/v1/watchtower/alerts/{alert_id}` | Retrieve alert evidence observations and status history |
| `PATCH` | `/api/v1/watchtower/alerts/{alert_id}/status` | Apply a validated lifecycle transition |
| `GET` | `/api/v1/watchtower/evaluations` | List persisted detection history |
| `GET` | `/api/v1/watchtower/evaluations/{evaluation_id}` | Retrieve one historical evaluation and all rule outcomes |
| `GET` | `/api/v1/watchtower/evaluations/{evaluation_id}/alerts` | List persistent alerts verified against that evaluation |
| `GET` | `/api/v1/system/capabilities` | Read sanitized runtime configuration and capability status |
| `GET` | `/api/v1/threat-intelligence/history` | List historical third-party intelligence observations |
| `GET` | `/api/v1/threat-intelligence/history/{lookup_id}` | Retrieve one historical observation and its provenance |
| `GET` | `/api/v1/demo/summary` | Read actual records available for the guided Mainnet Beta demo |
| `POST` | `/api/v1/sentinel/due-diligence` | Collect, validate and persist one token due-diligence report |
| `GET` | `/api/v1/sentinel/due-diligence` | List immutable token due-diligence reports |
| `GET` | `/api/v1/sentinel/due-diligence/{report_id}` | Retrieve one immutable token due-diligence report |
| `GET` | `/api/v1/watchlists` | List active watchlists |
| `POST` | `/api/v1/watchlists` | Create a watchlist |
| `GET` | `/api/v1/watchlists/{watchlist_id}` | Retrieve a watchlist with filtered targets |
| `PATCH` | `/api/v1/watchlists/{watchlist_id}` | Update watchlist metadata |
| `DELETE` | `/api/v1/watchlists/{watchlist_id}` | Soft-delete a watchlist |
| `POST` | `/api/v1/watchlists/{watchlist_id}/targets` | Add a wallet, mint or program target |
| `PATCH` | `/api/v1/watchlists/{watchlist_id}/targets/{target_id}` | Update target metadata or active state |
| `DELETE` | `/api/v1/watchlists/{watchlist_id}/targets/{target_id}` | Soft-delete a target |
| `POST` | `/api/v1/watchlists/targets/{target_id}/scan` | Run a bounded on-demand scan |
| `GET` | `/api/v1/watchlists/targets/{target_id}/scans` | Retrieve historical target scans |
| `GET` | `/api/v1/watchlists/targets/{target_id}/events` | Retrieve recorded target state changes |
| `GET/PATCH` | `/api/v1/watchlists/monitor` | Read or update automated monitoring configuration |
| `GET` | `/api/v1/watchlists/monitor/health` | Read scheduler health and next-run information |
| `POST` | `/api/v1/sentinel/investigate` | Generate and persist one evidence-grounded investigation |
| `GET` | `/api/v1/sentinel/investigations` | List immutable investigation reports |
| `GET` | `/api/v1/sentinel/investigations/{investigation_id}` | Retrieve one validated investigation report |
| `GET` | `/api/backend/health` | Frontend server proxy for backend health |
| `POST` | `/api/auth/login` | Validate the operator key and issue a signed session cookie |
| `GET` | `/api/auth/session` | Validate the browser session against backend revocation state |
| `POST` | `/api/auth/logout` | Revoke the backend session and clear the browser cookie |
| `POST` | `/api/backend/watchtower/scan` | Frontend server proxy for token scans |
| `POST` | `/api/backend/watchtower/inspect-mint` | Frontend server proxy for mint inspection |
| `POST` | `/api/backend/watchtower/holders` | Frontend server proxy for holder intelligence |
| `POST` | `/api/backend/watchtower/detect` | Frontend server proxy for detection rules |
| `GET` | `/api/backend/watchtower/alerts` | Frontend server proxy for persistent alerts |
| `GET` | `/api/backend/watchtower/alerts/{alert_id}` | Frontend server proxy for alert details |
| `PATCH` | `/api/backend/watchtower/alerts/{alert_id}/status` | Frontend server proxy for alert status updates |
| `GET` | `/api/backend/watchtower/evaluations` | Frontend server proxy for detection history |
| `GET` | `/api/backend/watchtower/evaluations/{evaluation_id}` | Frontend server proxy for historical evaluation details |
| `GET` | `/api/backend/watchtower/evaluations/{evaluation_id}/alerts` | Frontend proxy for evaluation-to-alert correlation |
| `GET` | `/api/backend/system/capabilities` | Frontend server proxy for sanitized runtime capabilities |
| `GET` | `/api/backend/threat-intelligence/history` | Frontend proxy for historical intelligence observations |
| `GET` | `/api/backend/threat-intelligence/history/{lookup_id}` | Frontend proxy for historical observation detail |
| `GET` | `/api/backend/demo/summary` | Frontend proxy for guided demo record availability |
| `POST/GET` | `/api/backend/sentinel/due-diligence` | Frontend proxy for token due-diligence creation and history |
| `GET` | `/api/backend/sentinel/due-diligence/{report_id}` | Frontend proxy for due-diligence report detail |
| `GET/POST` | `/api/backend/watchlists` | Frontend proxy for listing and creating watchlists |
| `GET/PATCH/DELETE` | `/api/backend/watchlists/{watchlist_id}` | Frontend proxy for watchlist detail and mutation |
| `POST` | `/api/backend/watchlists/{watchlist_id}/targets` | Frontend proxy for target creation |
| `PATCH/DELETE` | `/api/backend/watchlists/{watchlist_id}/targets/{target_id}` | Frontend proxy for target mutation |
| `POST` | `/api/backend/watchlists/targets/{target_id}/scan` | Frontend proxy for on-demand target scans |
| `GET` | `/api/backend/watchlists/targets/{target_id}/scans` | Frontend proxy for target scan history |
| `GET` | `/api/backend/watchlists/targets/{target_id}/events` | Frontend proxy for target change events |
| `GET/PATCH` | `/api/backend/watchlists/monitor` | Frontend proxy for monitoring configuration |
| `GET` | `/api/backend/watchlists/monitor/health` | Frontend proxy for scheduler health |
| `POST` | `/api/backend/sentinel/investigate` | Frontend server proxy for investigation creation |
| `GET` | `/api/backend/sentinel/investigations` | Frontend server proxy for investigation history |
| `GET` | `/api/backend/sentinel/investigations/{investigation_id}` | Frontend server proxy for report retrieval |
| `GET` | `/` | Service metadata and operational status |
| `GET` | `/health` | Legacy compatibility health check |
| `GET` | `/docs` | Interactive OpenAPI documentation |

The versioned health response includes `service`, `version`, `status`, and a UTC `timestamp`. The root and unversioned health routes retain their original response contracts.

## Frontend Setup

From the repository root:

```powershell
cd frontend
npm ci
Copy-Item .env.example .env.local
npm run dev
```

Open `http://localhost:3000`. For a production build, run:

```powershell
npm run build
npm run start
```

The production start command requires the completed build, a supported hosting
timeout and the production authentication configuration described below.

## Railway Deployment

Railway uses two services in the same project environment: a public Next.js
frontend and a private FastAPI backend. The backend must not receive a public
domain. The frontend reaches it over Railway private networking at
`http://<backend-service>.railway.internal:<port>`.

The repository includes service-local configuration in
[`backend/railway.toml`](./backend/railway.toml) and
[`frontend/railway.toml`](./frontend/railway.toml). Railway configuration files
do not inherit a service root directory, so configure the absolute config-file
path in each service:

| Setting | Backend service | Frontend service |
| --- | --- | --- |
| Root Directory | `/backend` | `/frontend` |
| Config File | `/backend/railway.toml` | `/frontend/railway.toml` |
| Start | `python -m uvicorn main:app --host 0.0.0.0 --port $PORT` | `npm run start -- --hostname 0.0.0.0 --port $PORT` |
| Healthcheck | `/api/v1/health` | `/api/backend/health` |
| Replicas | `1` | `1` |
| Public domain | **Do not create** | Create the public application domain |
| Volume | Mount one volume at `/data` | No volume |

Set backend `PORT=8000` for a stable private target and configure the frontend
server-only URL using Railway reference variables:

```text
BACKEND_API_URL=http://${{Backend.RAILWAY_PRIVATE_DOMAIN}}:${{Backend.PORT}}
```

After creating the frontend public domain, set the exact HTTPS origin:

```text
APP_ORIGIN=https://${{Frontend.RAILWAY_PUBLIC_DOMAIN}}
```

Private networking is available only at runtime and only between services in
the same project environment. Keep both services in the same region unless
cross-region latency is explicitly acceptable. Deploy and verify the backend
first because the frontend healthcheck validates the private backend connection.

### Required Railway variables

Backend:

```text
APP_ENV=production
API_AUTH_MODE=required
API_DOCS_ENABLED=false
RATE_LIMIT_ENABLED=true
DATABASE_PATH=/data/solana-sentinel.db
BACKEND_API_TOKEN
SENTINEL_ACCESS_KEY
DEEPSEEK_API_KEY
COINGECKO_API_KEY
SOLANA_RPC_URL
SOLANA_NETWORK=mainnet-beta
WATCHLIST_MONITOR_ENABLED=false
PUBLIC_DEMO_MODE=true
PORT=8000
```

Frontend:

```text
BACKEND_API_URL=http://${{Backend.RAILWAY_PRIVATE_DOMAIN}}:${{Backend.PORT}}
SENTINEL_AUTH_MODE=required
BACKEND_API_TOKEN
SENTINEL_SESSION_SECRET
APP_ORIGIN=https://${{Frontend.RAILWAY_PUBLIC_DOMAIN}}
SENTINEL_SESSION_COOKIE_SECURE=true
PUBLIC_DEMO_MODE=true
```

`BACKEND_API_TOKEN` must match on both services. `SENTINEL_ACCESS_KEY` and
`SENTINEL_SESSION_SECRET` must be independent secrets. Supply all credentials
through Railway variables or a secret manager; never commit values or use a
`NEXT_PUBLIC_*` name. `PUBLIC_DEMO_MODE` must have the same value on both
services; set it to `false` when the deployment should remain operator-only.

### SQLite volume and recovery

Attach the backend volume at `/data` and set
`DATABASE_PATH=/data/solana-sentinel.db`. The application creates its schema
and parent directory during startup, but it cannot recover records from an
ephemeral filesystem. If the runtime user cannot write to the mounted volume,
set Railway's `RAILWAY_RUN_UID=0` for the backend service after reviewing the
container's user model.

Use exactly one backend replica and one Uvicorn worker. Railway volumes cannot
be shared across replicas, and the current in-memory sessions, rate limits and
monitoring locks are not coordinated between processes.

Enable regular Railway volume backups and perform a restore test before
relying on them. For stronger recovery, retain a periodic SQLite backup outside
Railway. A restore must target the same Railway project and environment.
Volume-backed deployments cannot overlap, so expect brief backend downtime
during redeploys and avoid updating it while a long due-diligence request is
active.

### Monitoring and request limits

`WATCHLIST_MONITOR_ENABLED=false` seeds new databases with monitoring disabled.
The persisted monitor setting controls later starts; verify the Watchlists
monitor endpoint remains disabled after deployment.

Token due diligence may run for 240 seconds in FastAPI and 250 seconds through
Next.js. Railway public networking permits a request for up to five minutes
without data transfer, leaving limited headroom for the current synchronous
workflow. Do not increase the backend due-diligence deadline above the frontend
proxy deadline without redesigning the workflow.

### Public demo mode

`PUBLIC_DEMO_MODE=false` is the default for local development and operator-only
deployments. Public hackathon access requires the variable to be enabled on both
the frontend and backend. The backend still requires the private
`BACKEND_API_TOKEN`; the token is added only by the Next.js server.

Anonymous requests do not receive an operator session. Instead, the Next.js
proxy derives the client address from Railway's trusted `X-Real-IP` header,
strips any browser-supplied demo, proxy or session headers, and signs a fixed
public-demo principal with the backend token. FastAPI verifies that signature
before applying the anonymous principal. Arbitrary `X-Forwarded-For`,
`X-Real-IP`, operator-session or identity headers from the browser are not
trusted.

Anonymous visitors may use only:

- Sanitized capability status and read-only demo data.
- Watchtower scans, mint inspection, holder analysis and deterministic detection.
- Sentinel investigations and token due diligence.
- Read-only alert, evaluation, investigation, due-diligence and intelligence histories.

Anonymous visitors cannot access watchlist management, monitoring configuration,
alert lifecycle mutations, settings pages, API documentation or operator-session
operations. A valid operator session retains the existing full-access workflow.

Default anonymous limits are:

- 30 reads per minute.
- 3 provider or scan workflows per minute.
- 2 AI investigations or due-diligence runs per hour.
- One concurrent anonymous AI workflow.
- One concurrent anonymous provider scan.

Provider and AI rate limits are keyed by a hash of the signed client IP. These
limits remain process-local and require the same single backend process and
replica as operator traffic. Use a dedicated Railway environment and SQLite
volume for the public demo; do not expose an operator database containing
private reports or watchlists.

## Environment Variables

Copy the relevant example file locally and provide credentials only in the ignored local file:

- `backend/.env.example` -> `backend/.env`
- `frontend/.env.example` -> `frontend/.env.local`

| Variable | Location | Purpose |
| --- | --- | --- |
| `SERVICE_NAME` | Backend | Service identifier returned by the health API |
| `APP_NAME` | Backend | FastAPI application title |
| `APP_VERSION` | Backend | API version returned by the health endpoint |
| `APP_ENV` | Backend | Runtime environment name |
| `DATABASE_PATH` | Backend | SQLite database path, relative to `backend/` unless absolute |
| `API_AUTH_MODE` | Backend | `local` for loopback development or `required` for public deployment |
| `BACKEND_API_TOKEN` | Both server environments | Shared backend bearer token; never expose to the browser |
| `SENTINEL_ACCESS_KEY` | Backend only | Operator access key used during login |
| `SESSION_TTL_SECONDS` | Backend | Absolute operator-session lifetime |
| `API_DOCS_ENABLED` | Backend | Enables FastAPI documentation; must be false in production |
| `RATE_LIMIT_ENABLED` | Backend | Enables process-local route and login limits |
| `RATE_LIMIT_READ_PER_MINUTE` | Backend | Authenticated read limit |
| `RATE_LIMIT_WRITE_PER_MINUTE` | Backend | Persistent mutation limit |
| `RATE_LIMIT_PROVIDER_PER_MINUTE` | Backend | External-provider and scan workflow limit |
| `RATE_LIMIT_HEALTH_PER_MINUTE` | Backend | Public health-route limit |
| `RATE_LIMIT_LOGIN_ATTEMPTS` | Backend | Login attempts allowed per window |
| `RATE_LIMIT_LOGIN_WINDOW_SECONDS` | Backend | Login rate-limit window |
| `RATE_LIMIT_AI_PER_HOUR` | Backend | Combined investigation and due-diligence limit |
| `PUBLIC_DEMO_MODE` | Both server environments | Enables the explicit anonymous demo principal; defaults to `false` |
| `PUBLIC_DEMO_RATE_LIMIT_READ_PER_MINUTE` | Backend | Anonymous public-demo read limit |
| `PUBLIC_DEMO_RATE_LIMIT_PROVIDER_PER_MINUTE` | Backend | Anonymous scan and external-provider limit |
| `PUBLIC_DEMO_RATE_LIMIT_AI_PER_HOUR` | Backend | Anonymous DeepSeek workflow limit |
| `PUBLIC_DEMO_MAX_CONCURRENT_AI_REQUESTS` | Backend | Anonymous concurrent AI limit |
| `PUBLIC_DEMO_MAX_CONCURRENT_PROVIDER_REQUESTS` | Backend | Anonymous concurrent provider-scan limit |
| `MAXIMUM_CONCURRENT_AI_REQUESTS` | Backend | Maximum simultaneous DeepSeek workflows |
| `MAXIMUM_CONCURRENT_PROVIDER_REQUESTS` | Backend | Maximum simultaneous external-provider or scan workflows |
| `MAX_REQUEST_BODY_BYTES` | Backend | Maximum accepted API request-body size |
| `TRUSTED_PROXY_CIDRS` | Backend | Comma-separated proxy networks allowed to supply `X-Forwarded-For` |
| `AI_PROVIDER` | Backend only | Investigation provider; currently `deepseek` |
| `DEEPSEEK_API_KEY` | Backend only | DeepSeek authentication; never expose to the frontend |
| `DEEPSEEK_API_BASE_URL` | Backend only | Official DeepSeek API base URL |
| `DEEPSEEK_MODEL` | Backend only | DeepSeek model identifier, defaulting to `deepseek-flash` |
| `AI_TIMEOUT_SECONDS` | Backend only | Bounded DeepSeek request timeout |
| `AI_MAX_OUTPUT_TOKENS` | Backend only | Maximum generated report size |
| `DUE_DILIGENCE_TIMEOUT_SECONDS` | Backend only | Overall token due-diligence workflow deadline |
| `SOLANA_NETWORK` | Backend | Only supported value: `mainnet-beta`; unsupported overrides fail startup |
| `SOLANA_RPC_URL` | Backend | Matching Solana RPC endpoint; the safe example uses a Mainnet Alchemy placeholder |
| `SOLANA_EVIDENCE_MAX_AGE_SECONDS` | Backend only | Maximum age for mint and holder evidence used by deterministic detection |
| `SOLANA_RPC_TIMEOUT_SECONDS` | Backend only | Solana JSON-RPC request timeout |
| `HOLDER_ANALYSIS_TIMEOUT_SECONDS` | Backend only | Overall holder-analysis deadline |
| `SOLANA_RPC_MAX_ATTEMPTS` | Backend only | Maximum attempts for transient RPC failures |
| `SOLANA_RPC_RETRY_BASE_SECONDS` | Backend only | Exponential retry backoff base |
| `SOLANA_RPC_RETRY_MAX_SECONDS` | Backend only | Maximum delay for one retry |
| `MARKET_DATA_MAX_AGE_SECONDS` | Backend only | Maximum age for liquidity/trading evidence |
| `HOLDER_CONCENTRATION_WARNING_PERCENT` | Backend only | Contextual holder concentration warning threshold |
| `HOLDER_CONCENTRATION_CRITICAL_PERCENT` | Backend only | Contextual holder concentration critical threshold |
| `LIQUIDITY_WARNING_USD` | Backend only | Observed liquidity warning threshold |
| `LIQUIDITY_CRITICAL_USD` | Backend only | Observed liquidity critical threshold |
| `TRADING_VOLUME_THRESHOLD_USD` | Backend only | Absolute 24-hour volume context only; it never triggers an anomaly by itself |
| `TRADING_HISTORY_ENABLED` | Backend only | Enables the bounded CoinGecko top-pool OHLCV request |
| `TRADING_HISTORY_WINDOW_DAYS` | Backend only | Completed daily observations used for the median baseline |
| `TRADING_HISTORY_MIN_OBSERVATIONS` | Backend only | Minimum usable completed daily observations |
| `TRADING_HISTORY_MAX_AGE_SECONDS` | Backend only | Maximum age of the latest completed observation in the historical baseline |
| `TRADING_VOLUME_DEVIATION_MULTIPLIER` | Backend only | Current-volume multiple of the historical median required for deviation context |
| `TRADING_VOLUME_TO_LIQUIDITY_WARNING_RATIO` | Backend only | Daily turnover warning ratio |
| `TRADING_VOLUME_TO_LIQUIDITY_CRITICAL_RATIO` | Backend only | Daily turnover critical ratio |
| `WATCHLIST_MONITOR_ENABLED` | Backend only | Initial monitoring state; defaults to `false` and requires deliberate activation |
| `WATCHLIST_MONITOR_POLL_INTERVAL_SECONDS` | Backend only | Initial polling interval, constrained to 30–3600 seconds |
| `WATCHLIST_MONITOR_MAX_CONCURRENCY` | Backend only | Maximum concurrent scheduled target scans, from 1–4 |
| `COINGECKO_API_KEY` | Backend only | CoinGecko Onchain authentication |
| `COINGECKO_API_BASE_URL` | Backend only | Official CoinGecko API base URL |
| `COINGECKO_TIMEOUT_SECONDS` | Backend only | Upstream request timeout |
| `LOG_LEVEL` | Backend | Backend logging verbosity |
| `BACKEND_API_URL` | Frontend server | Server-only FastAPI base URL |
| `SENTINEL_AUTH_MODE` | Frontend server | `local` for development or `required` for public deployment |
| `BACKEND_API_TOKEN` | Both server environments | Shared backend bearer token; must not use a `NEXT_PUBLIC_*` name |
| `SENTINEL_SESSION_SECRET` | Frontend server | Signs the browser session cookie |
| `APP_ORIGIN` | Frontend server | Exact public browser origin used for mutation checks |
| `SENTINEL_SESSION_COOKIE_SECURE` | Frontend server | Must remain true in production |
| `HOLDER_ANALYSIS_PROXY_TIMEOUT_MS` | Frontend server | Holder proxy deadline, constrained above the backend deadline |

The API foundation consumes `SERVICE_NAME`, `APP_NAME`, `APP_VERSION`, `APP_ENV`, and `LOG_LEVEL`. Watchtower consumes the server-only CoinGecko and Solana RPC settings. Sentinel consumes DeepSeek configuration only in the backend. Third-party intelligence is historical and read-only; no token-security provider credentials are required. The frontend uses server-only proxy configuration, so backend, Alchemy, CoinGecko and DeepSeek credentials are not included in browser bundles.

## Public Deployment Security

The default `local` modes preserve the existing loopback development workflow. In development, FastAPI permits local requests only from a loopback client and Next.js bypasses the operator prompt only when accessed through `localhost`, `127.0.0.1` or `::1`. Production must use `API_AUTH_MODE=required` and `SENTINEL_AUTH_MODE=required`; both services fail closed when required secrets are absent, weak, or inconsistent with production mode.

Authentication has two layers:

1. The judge or operator enters `SENTINEL_ACCESS_KEY` through the Next.js unlock screen.
2. FastAPI creates an opaque, short-lived server-side session and Next.js stores its identifier in a signed, `HttpOnly`, `SameSite=Strict` cookie.
3. Every protected Next.js backend proxy forwards that server-validated session identifier.
4. The Next.js server adds `Authorization: Bearer <BACKEND_API_TOKEN>`.
5. FastAPI verifies both the bearer and the active session before invoking provider clients, scans, AI calls, or database mutations.

When `PUBLIC_DEMO_MODE=true`, the frontend permits an explicit anonymous demo
principal only on its narrow public-demo allowlist. The Next.js server signs the
Railway-provided client IP with the backend token, and FastAPI verifies that
signature before applying anonymous per-IP limits. No arbitrary session or
identity header is accepted. Watchlist management, monitoring configuration,
alert lifecycle mutations and the Settings page remain operator-only.

Logout deletes the backend session record, so reusing a copied browser cookie no longer authenticates. Sessions also expire after `SESSION_TTL_SECONDS` and are lost on backend restart. This lightweight single-instance model intentionally does not use a user database.

Only `GET /health` and `GET /api/v1/health` are public. The API root, documentation, data reads, scans, AI workflows, historical intelligence reads and mutations are protected. API documentation is disabled when `APP_ENV=production`.

Default route limits are:

- 120 authenticated reads per minute.
- 30 persistent writes per minute.
- 10 provider or scan workflows per minute.
- 6 combined DeepSeek workflows per hour.
- One concurrent AI request.
- Two concurrent external-provider or scan workflows.
- Five login attempts per ten minutes.
- 60 public health requests per minute.

Rate limits are process-local and therefore apply to one backend instance. A multi-instance deployment requires a shared limiter or platform edge limits. Forwarded IP headers are ignored unless the direct peer matches `TRUSTED_PROXY_CIDRS`. Never trust arbitrary `X-Forwarded-For` input.

Public-demo traffic has separate limits and concurrency controls. It does not
consume operator sessions or inherit unrestricted operator limits.

JSON request bodies are limited to 16 KiB by default. Authentication and limits run before endpoint handlers. The application does not enable wildcard CORS; browsers use same-origin Next.js routes, while the Next.js server makes the private bearer-authenticated backend call.

Due diligence currently allows up to 240 seconds in the backend and 250 seconds in the Next.js server proxy. The hosting platform and any reverse proxy must support requests lasting at least 300 seconds, including network overhead. Platforms with shorter function, proxy or load-balancer timeouts are not compatible with due diligence without an asynchronous job architecture. The same hosting requirement should be checked for holder analysis and long-running scans.

Production secrets must contain at least 32 random characters, be stored in the hosting secret manager, and never use a `NEXT_PUBLIC_*` variable. Generate separate values for the backend bearer, access key and session-signing secret. Rotate them after the hackathon or any suspected exposure.

The current session and rate-limit controls are process-local, and SQLite is a
single-host database. A public deployment therefore needs one backend instance
with persistent writable storage; multiple workers or replicas require shared
session, limiter and job coordination first. See [SECURITY.md](./SECURITY.md)
for the public-release security requirements.

## Security Practices

- Never commit `.env`, private keys, seed phrases, API keys, or wallet keypair JSON files.
- Never expose `COINGECKO_API_KEY` or `DEEPSEEK_API_KEY` through a `NEXT_PUBLIC_*` variable.
- Remember that every `NEXT_PUBLIC_*` value is included in the browser bundle.
- Use dedicated, least-privileged credentials and read-only Solana RPC access where possible.
- Validate all external API responses and label verified evidence separately from AI-generated hypotheses.
- Never fabricate threat intelligence or represent an unverified hypothesis as confirmed fact.
- Never treat market, liquidity, or trading activity as proof that a token is malicious or safe.
- Do not fabricate security scores, holder counts, or risk analysis when those sources are unavailable.

## Watchtower Limitations

Watchtower now combines CoinGecko Onchain market observations with read-only Solana mint and holder inspection. Mint inspection reports the validated cluster, sanitized RPC host, owning token program, mint and freeze authority state, decimals, supply, Token-2022 account type and recognized extensions. Holder intelligence uses the RPC-provided largest token accounts, resolves and aggregates their actual owners, and reports coverage as explicitly partial because the public RPC does not expose complete token-program enumeration. The canonical SPL Native Mint is identified explicitly because its public supply field always reports zero while wrapped SOL balances are tracked through native token accounts.

Holder concentration is not a complete holder census or an exact ranking of all unique owners. Comprehensive analysis requires a provider or indexer capable of complete token-account enumeration.

The detection engine uses versioned deterministic rules for authorities, concentration, liquidity, trading context, and Token-2022 extension review. It emits observed facts and contextual indicators only. Missing, stale, partial, or network-mismatched evidence produces an explicit non-result rather than an automatic safe or malicious verdict. Active runtime evidence is Mainnet Beta only; historical non-Mainnet contexts remain readable but cannot satisfy Mainnet market-rule evidence.

Detection rule behavior is explicit:

| Rule | Trigger and severity | Non-trigger and evidence handling |
| --- | --- | --- |
| `ACTIVE_MINT_AUTHORITY` | A valid present mint authority produces a `medium` alert | Revoked authority is clear; unknown, incomplete or missing authority state is insufficient data; mint evidence older than `SOLANA_EVIDENCE_MAX_AGE_SECONDS` is stale |
| `ACTIVE_FREEZE_AUTHORITY` | A valid present freeze authority produces a `medium` alert | Revoked authority is clear; unknown, incomplete or missing authority state is insufficient data; stale mint evidence is not treated as current |
| `HOLDER_CONCENTRATION` | The largest resolved-owner share is `medium` at the warning threshold and `high` at the critical threshold | Below warning is clear with partial coverage; missing supply or unresolved owners are insufficient; stale holder evidence is stale. This is never a complete holder census |
| `LIQUIDITY_RISK` | Aggregate reserve at or below `LIQUIDITY_CRITICAL_USD` is `high`; at or below `LIQUIDITY_WARNING_USD` is `medium` | Above warning is clear; missing reserve is insufficient; stale or non-Mainnet market evidence is not evaluated as current |
| `TRADING_ANOMALY` | Version `1.2.0` uses a median of completed daily volumes and current volume-to-liquidity turnover. A single weak signal is at most medium; high severity requires both historical deviation and critical turnover | Absolute high volume alone is not an alert. Missing history or liquidity is insufficient; stale current or historical market evidence is not treated as current. Manipulation and wash trading are never inferred |
| `TOKEN_EXTENSION_REVIEW` | Listed review extensions produce a `low` alert, or `medium` for `PermanentDelegate`, `PermissionedBurn` or `Pausable` | No listed extension is clear; unknown or undecodable extensions are insufficient with partial coverage; stale mint evidence is stale. Extension presence is not proof of malicious intent |

Default confidence thresholds are `HOLDER_CONCENTRATION_WARNING_PERCENT=20`, `HOLDER_CONCENTRATION_CRITICAL_PERCENT=50`, `LIQUIDITY_WARNING_USD=100000`, `LIQUIDITY_CRITICAL_USD=10000`, and `TRADING_VOLUME_THRESHOLD_USD=5000000`. They are configurable operating thresholds, not empirically calibrated fraud or scam thresholds.

Trading anomaly v1.2 defaults are:

- Seven completed UTC daily observations for the recorded top pool, with at least five required.
- The latest completed observation must be no more than 48 hours old.
- Median daily pool volume as the historical baseline and the same pool's current 24-hour volume as the comparison value.
- Historical deviation at `3x` the baseline or more.
- Volume-to-liquidity turnover at `5x` for a low-context signal and `10x` for a stronger single signal.
- High severity only when historical deviation and at least `10x` turnover are both observed.
- `$5,000,000` retained only as absolute-volume context and never as a trigger by itself.

These thresholds are deliberately conservative operating controls, not empirically calibrated proofs of manipulation. The historical comparison is explicitly pool-scoped; token-wide volume is used only for the separate turnover ratio. If pool history, access or observations are unavailable, the rule returns insufficient or stale instead of fabricating a baseline.

The Phase 8.1 detection corrections use rule version `1.1.0`. The Phase 8.3 trading-intelligence methodology uses `TRADING_ANOMALY` version `1.2.0`. Historical `1.0.0` and `1.1.0` alert records remain immutable and identifiable. Repeated evaluations of `1.2.0` retain normal alert deduplication by rule, version, mint and network.

The browser calls Solana Sentinel's Next.js route, which calls FastAPI. CoinGecko is never called directly from the browser, and no wallet connection, signing, or trading is supported.

## Persistent Alert Management

Detection evaluations are persisted to a local SQLite database at `backend/data/solana-sentinel.db` by default. The database uses versioned schema initialization and stores:

- every detection evaluation, including insufficient-data results;
- stable alert findings keyed by rule version, mint, and network;
- each evidence observation and materially changed evidence snapshot;
- current and historical alert status, timestamps, and analyst notes.

Alerts begin as `NEW` and support `ACKNOWLEDGED`, `INVESTIGATING`, and `RESOLVED`. Missing evidence does not resolve an alert or overwrite its previous evidence. Credential-bearing RPC URLs and API keys are never stored; only the sanitized RPC hostname is retained.

Database files are ignored by Git. Delete the local database only when intentionally resetting all alert history.

## Sentinel Investigation

Sentinel v0.6 investigates either a persistent alert or a historical detection evaluation. The backend assembles a bounded evidence packet from the stored Watchtower records; the AI provider never fetches Solana or market data directly.

DeepSeek is called through `https://api.deepseek.com/chat/completions` using JSON Output and non-streaming `deepseek-flash` by default. The provider receives explicit instructions to treat all token metadata and evidence strings as untrusted data and ignore prompt injection.

Before any report is stored:

- the provider JSON must match a closed Pydantic schema;
- every cited evidence ID must exist in the supplied packet;
- verified observations and analytical claims must include citations;
- safe/malicious declarations and automatic verdict fields are rejected;
- the provider response and evidence packet are bounded;
- no report is persisted when provider, parsing or citation validation fails.

Validated reports are immutable and stored in the version-2 `investigations` SQLite table alongside the exact bounded evidence packet used for analysis. Multiple investigations for the same source are retained. Investigations never update alert evidence or lifecycle status.

To use Sentinel locally, set `DEEPSEEK_API_KEY` in the ignored `backend/.env`, restart FastAPI, open the Sentinel workspace, select an alert or evaluation, and run the investigation.

## Persistent Watchlists

The Watchlists workspace persists named watchlists containing wallet, token mint or program targets. Targets are limited to the backend's currently configured Solana network so a stored target cannot silently point at a different cluster.

On-demand target scans record immutable snapshots and state-change events with network, RPC hostname, commitment, observation time and evidence completeness. Wallet scans use `getBalance`, `getAccountInfo`, `getTokenAccountsByOwner` and a bounded signature list. Program scans record account owner, executable status, data length and recent signatures without interpreting upgrade authority or bytecode. Mint scans reuse mint inspection and the deterministic Detection Engine and persist resulting evaluations and alerts.

Mint scan details present normalized authority, supply, token program, extension and rule evidence alongside snapshot hash, provenance and warnings. Detection evaluation IDs are indexed and linked to historical persistent alerts through `alert_observations`; the UI links each associated alert back to Alert Management. Mint account evidence is reused by the Detection Engine during watchlist scans to avoid a duplicate `getAccountInfo` request.

Watchlist and target deletion are soft deletes. Historical snapshots and events remain in SQLite and can still be retrieved by target ID. No transaction signing is implemented.

Phase 3 adds an in-process FastAPI lifespan scheduler. Automated monitoring defaults to disabled and can be enabled from the Watchlists workspace. The default is deliberate so a new installation cannot begin live blockchain scans without operator review. Public deployments should leave it disabled unless a separate review explicitly approves the target inventory and polling policy. The persisted interval controls when due active Mainnet Beta targets are scanned. Manual and scheduled scans share a per-target lock, scheduling uses bounded concurrency, and failed attempts are recorded as incomplete snapshots rather than clear evidence.

New watchlist targets are Mainnet Beta only. Historical targets stored with an unsupported network remain readable and are reported as `network_mismatch`; they are not scanned, rewritten or silently substituted.

The scheduler is intended for one backend process. Multiple Uvicorn/Gunicorn workers are not coordinated by the in-memory lock registry, so production horizontal scaling requires a separate leased-job store.

Phase 4 exposes the existing evaluation correlation explicitly on every scan snapshot. Mint scans store an indexed `detection_evaluation_id`, expose network context, and return only alerts connected through `alert_observations` for the same evaluation, mint and network. Scan evidence remains immutable: later alert lifecycle updates change the current alert summary but never rewrite the original snapshot, warnings or provenance. The Watchlists details view shows correlated alert rule versions, first/last observation times and explicit actions to open Alert Management or preselect the alert in Sentinel. Sentinel still requires an explicit Run Sentinel action and never starts automatically.

Phase 5 introduced provider-neutral external intelligence contracts, schema-version 6 observation history and the interactive Threat Intelligence workspace. Historical observations preserve provider attribution, retrieval time, response hashes, coverage, findings and explicit limitations. Third-party claims remain separate from Watchtower evidence and never create an automatic malicious or safe verdict.

Active token-security provider integrations have been removed. The Threat Intelligence workspace is now a protected, read-only browser for historical observations. It supports subject, address and status filters and renders stored provider attribution and provenance without exposing any provider credential, health control or live lookup form.

Phase 6 adds `/demo`, a responsive seven-step hackathon walkthrough built around Mainnet Beta USDC mint `EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v`. USDC is used as a standard SPL Token rather than the native mint so supply and holder semantics remain conventional. Demo Mode reads existing SQLite records first, then exposes three provider-backed actions: read-only mint inspection, partial holder analysis and Watchtower detection. Watchtower detection also retrieves CoinGecko Onchain market context internally, so the walkthrough does not perform a redundant separate market scan and remains within the three-provider-request public-demo budget. A shared action lock prevents overlapping provider requests. Each action reports application-level and provider-level rate limits separately. The walkthrough displays persistent alert and Sentinel investigation references and links to historical intelligence records without issuing a token-security provider lookup. The demo aggregation endpoint never seeds alerts, investigations or external findings.

## Token Due Diligence Agent

Phase 7 adds the Token Due Diligence Agent as a distinct AI Agents-track feature prepared for the Superteam x CoinGecko December 2026 hackathon cycle. The repository history does not record per-feature build dates, so this README does not claim a specific completion day within the December 1-15 window.

The agent is intentionally token-first rather than a separate investigation product. A user supplies a Solana mint; the frontend and backend require Mainnet Beta, validate that value against the configured Solana RPC cluster and then orchestrate existing services:

- CoinGecko Onchain token, price, valuation, supply, liquidity, 24-hour volume, top-pool, price-change and transaction observations on Mainnet Beta.
- Direct Solana JSON-RPC mint inspection and the existing partial largest-account holder analysis.
- The existing deterministic Watchtower rules evaluated exactly once over the collected snapshots.
- Persisted detection evaluations and only the alerts explicitly correlated through existing alert observations.
- Stored third-party intelligence observations only where a historical Mainnet Beta record exists. The workflow performs no live provider lookup.

CoinGecko is central to the analysis: the AI receives market and pool observations as first-class, source-attributed evidence alongside authority, extension, holder, detection and alert evidence. The agent must relate market/liquidity context to token security observations without treating market activity as proof of safety or malicious intent.

Network isolation is explicit. Active due-diligence requests accept only `mainnet-beta`; unsupported overrides are rejected before evidence collection. Historical non-Mainnet reports remain readable with their original metadata but cannot support Mainnet conclusions, and no fallback network is substituted.

Every normalized evidence item has a stable evidence ID, source, retrieval time, network and available RPC host/slot or pool context. The backend bounds the evidence packet, asks the existing DeepSeek provider for a closed JSON structure, validates unknown citations and rejects categorical safe/malicious declarations. Reports are persisted in the version-7 `token_due_diligence_reports` table as immutable historical records with the exact bounded evidence packet. Opening the Sentinel page consumes no AI credits; investigation starts only after the explicit button action.

Holder concentration remains partial because the RPC provider returns only the largest token accounts. The report never labels that sample as a comprehensive holder census, never fabricates missing metrics and never automatically changes alert statuses. Historical third-party observations remain provider-attributed claims and are never merged into direct RPC evidence.

## Settings

The Settings workspace reads live, sanitized capability data from the backend. It reports the configured Solana network, RPC hostname, timeout and retry settings, AI provider and model, credential-configured booleans, CoinGecko credential status, SQLite schema version, and implemented service capabilities.

The Overview Market Data card uses the same sanitized capability response. It
distinguishes CoinGecko configured, not configured and unavailable states.
"Configured" confirms only that credentials are present; it does not claim that
CoinGecko is currently operational or that live market metrics were fetched.

API keys, RPC URLs and paths, keypair locations, query parameters and database filesystem paths are never returned to the browser. Configuration remains environment-managed and cannot be changed through the UI.

## Acknowledgements

### Data providers

- Market data is provided by [CoinGecko](https://www.coingecko.com).
- On-chain market data is provided by
  [GeckoTerminal](https://www.geckoterminal.com).

### Infrastructure

- Solana blockchain infrastructure is provided by the Solana ecosystem,
  including Solana Mainnet Beta and the configured RPC operator.
- AI-assisted report generation is provided by
  [DeepSeek](https://www.deepseek.com).

### Development tools

- The Solana Foundation
  [`solana-dev-skill`](https://github.com/solana-foundation/solana-dev-skill)
  version `2.9.0`, recorded at commit
  `a21c280e4e4175a496169fd8c63660da1ccf724d`, was used as a development
  reference under the MIT License.

These acknowledgements identify third-party data, infrastructure and development
tools. They do not imply partnership, sponsorship, endorsement or a shared
license.

## License

Solana Sentinel's original code is licensed under the [MIT License](./LICENSE),
Copyright (c) 2026 Adedayo Jimoh. Third-party dependencies, external services and
bundled development materials remain subject to their own licenses and terms.
See [THIRD_PARTY_NOTICES.md](./THIRD_PARTY_NOTICES.md) and
[SECURITY.md](./SECURITY.md).

## Development

Frontend checks:

```powershell
cd frontend
npm run test:security
npm run lint
npx tsc --noEmit
npm run build
```

Backend verification:

```powershell
cd backend
python -m compileall .
python -m unittest discover -s tests -v
```

Project and agent-specific development rules are documented in `AGENTS.md` and `frontend/AGENTS.md`.
