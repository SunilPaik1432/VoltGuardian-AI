# VoltGuardian AI

**HackSmart 2.0 · Track 3 · Station Back in Service**

A local incident command console for a simulated Pune battery-swap network. A fault immediately removes a site from routing. LangGraph evaluates the readings, displays approved checks and finds stocked alternatives. An assigned technician records the repair. Only an administrator can restore service after two consecutive healthy readings.

Everything shown is simulated. This project has no connection to charging hardware, emergency dispatch or production fleets. It issues no equipment commands.

![Simulated Pune operations console with station health, dispatch queue and station map](reports/overview.png)

## Offline reviewer walkthrough

Open **Incident-Review.html** to inspect a completed simulated overheating incident, including all eight audit events, the alternative stations, both readings and the rejected early closure. The underlying API export is in [incident-7.json](reports/incident-7.json).

Open **VoltGuardian-Demo.html** in a browser. Choose Play or use the arrow keys to follow the recorded simulation. No server, credentials, or internet connection is required. For a live interactive session, use the setup below.

To record another walkthrough after installing Playwright and starting the application, run `node web/record-demo.cjs` from the project root. It uses a stocked online site, creates and closes one simulated incident and replaces the local walkthrough. The recording contains screenshots only. The recording script uses the same PLAYWRIGHT_BROWSERS_PATH as the tests.

## Run on Windows without Docker

Extract the ZIP and run **Start-Local.cmd** with Python 3.12 and Node.js 22+ installed. The first launch installs dependencies, builds Next.js and starts the local API and dashboard. Wait for the Ready message and visit [the console](http://127.0.0.1:3017). Use Ctrl+C in the same terminal to stop both processes. This launcher uses SQLite and process-local counters by default. See the native instructions below for the individual commands.

## Run with Compose

The database and Redis containers passed integration checks with a native API. Local builds of the application images stalled during dependency installation. For judging, use the offline replay or the native setup above. See [the Docker log](reports/docker.txt).

**Windows quick start** — Extract the ZIP, start Docker in Linux container mode and double-click **Start-VoltGuardian.cmd**. It generates local credentials with Node.js or Python, preserves an existing .env, starts Compose and opens the dashboard after the health checks pass. Double-click **Stop-VoltGuardian.cmd** to stop the Compose services and preserve the data. The first build needs network access.

Use Docker Engine with Compose v2 in Linux container mode and Python 3.12 for the one-time local secret generator. Run from the project root on D:. All published ports bind to loopback. Docker manages its own volumes and layers. Configure its data directory on D: before starting if needed.

~~~powershell
python scripts/setup.py
docker compose up -d --build --wait
docker compose ps
~~~

The setup script preserves an existing .env. On first use it generates random JWT and database secrets and sets the documented simulation password. If creating .env manually, set JWT_SECRET to at least 32 random characters, POSTGRES_PASSWORD to a random alphanumeric value and DEMO_PASSWORD to at least 11 characters.

Open [the console](http://127.0.0.1:3017) and [interactive API docs](http://127.0.0.1:8017/docs). The API health probe is [here](http://127.0.0.1:8017/health). Stop with `docker compose down`. The volumes preserve incidents between runs.

| Demo username | Authority |
|---|---|
| admin | Report, dispatch, capture telemetry and approve reopening |
| partner | Report and acknowledge remote safety checks |
| tech1 or tech2 | Work assigned incidents, record evidence and collect readings |
| driver | See availability and alternatives without private repair notes or audit history |

The local demo password is **VoltDemo!42**. Use separate browser profiles for simultaneous roles. These public credentials are exclusively for local judging. Before any shared deployment replace the shared password, provision individual credentials, remove the demo hints, configure TLS and restrict origins. The API supports ADMIN_PASSWORD, PARTNER_PASSWORD, TECH1_PASSWORD, TECH2_PASSWORD and DRIVER_PASSWORD overrides in its process environment. Pass them explicitly into the API container when using Compose.

## Reviewer walkthrough

1. Sign in as partner. Choose an online station, report a fault and confirm the displayed checks. Open Driver impact to see alternatives. Empty, unhealthy and unavailable sites are excluded.
2. As admin, open the same incident and assign tech1. Assignment can bypass the optional checklist so an urgent dispatch is never blocked.
3. As tech1, start the repair and record a simulated inspection result of three or more words and at least 15 characters. Capture Healthy, Power outage, Healthy. The incident remains open.
4. Capture another Healthy reading. As admin, inspect the evidence and close the incident within ten minutes of the latest sample. A new fault sample invalidates verification. The station reappears as online only after approval.
5. Review the timeline and download the recovery report under Analytics. Refresh to check persistence. See [recording script](docs/DEMO.md).

## Architecture

~~~mermaid
flowchart LR
  UI[Next.js + Tailwind] -->|JWT and command UUID| API[FastAPI]
  API -->|authenticated revision events| UI
  API --> Rate[Redis rate counters]
  API --> Flow[Transition policy]
  Flow --> Agents[LangGraph]
  Agents -. optional .-> Model[Local Ollama]
  Flow --> DB[(PostgreSQL)]
  DB --> History[Append-only audit and replay records]
~~~

~~~mermaid
flowchart TD
  A[Report and simulated telemetry] --> B[Diagnostic agent]
  A --> C[Routing agent]
  B --> D[Label review with deterministic fallback]
  B --> E[Safety allowlist]
  C --> F[Dispatch queue and driver alternatives]
  D --> F
  E --> F
  F --> G[Admin assigns technician]
  G --> H[Technician records evidence]
  H --> I{Two healthy readings?}
  I -->|No| J[Keep station unavailable]
  J --> I
  I -->|Yes| K{Fresh readings and admin approval?}
  K -->|No| J
  K -->|Yes| L[Close and restore routing]
~~~

**Decisions.** The ten locations, station IDs, inventory and initial faults are deterministic. Seed times are relative to first startup. Temperatures, voltage, output, pack current and heartbeat are interpreted as simulated active-session signals. Confidence is a rule weight, not a calibrated probability. Alternatives rank by Haversine kilometres plus 2 divided by available batteries. Distances are straight-line estimates. SLA budgets are demo assumptions of 30 minutes for critical cases and 90 for others. Downtime runs from report to administrative closure or the current time.

**Reliability.** A database transaction locks one fleet snapshot, records the command UUID and writes the audit event atomically. Concurrent commands serialize, identical retries replay their original result and altered payloads conflict. The API retries transient storage failures. Database triggers reject audit changes through ordinary update and delete statements. Database owners remain trusted. Redis supplies per-IP rate limits with a process-local fallback. WebSockets signal committed revisions and clients refetch authorized state. Browser notifications stay inside the app.

**Scale and safety boundary.** The single snapshot simplifies concurrency for a small demo fleet. Split it into per-station records and paginate history before large deployments. The evidence gate checks provenance and minimum content, without validating real-world repairs. Samples are explicitly generated by operators. Replace the simulator with authenticated hardware telemetry and independently validate safety rules before real use. There is no autonomous physical intervention.

### Optional local model

Rules work offline by default. To enable the Compose model service, run `docker compose --profile ollama up -d ollama`, then `docker compose exec ollama ollama pull qwen2.5:0.5b`. Set OLLAMA_MODEL=qwen2.5:0.5b in .env and recreate the API with `docker compose up -d api`. Download requires internet and local disk. The reviewer sees only numeric readings and a heartbeat flag. Only a matching fault label is accepted. Timeouts, unexpected text and disagreement fall back to rules. Generated prose cannot become partner instructions.

To test a local model with the native backend, set OLLAMA_MODEL to a model installed in Ollama and optionally set OLLAMA_URL to its loopback address. Run `.runtime\Scripts\python scripts/check_ollama.py`. The script warms the model and checks all five labels. It reports fallbacks separately. Start the API with the same environment for live review.

## Native Windows alternative

Use Python 3.12 and Node 22 or newer. Stop the Compose web and API services first. The default native backend uses a persistent SQLite file and process-local rate limits. Set DATABASE_URL and REDIS_URL for service-backed operation. To avoid writing package caches to C:, start each terminal at the project root and use the cache environment variables below.

~~~powershell
$env:PIP_CACHE_DIR="$PWD\.cache\pip"
$env:npm_config_cache="$PWD\.cache\npm"
$env:NEXT_TELEMETRY_DISABLED="1"
python scripts/setup.py
python -m venv .runtime
.runtime\Scripts\python -m pip install -r requirements.txt
.runtime\Scripts\python -m uvicorn app:app --env-file .env --host 127.0.0.1 --port 8017
~~~

In another terminal run

~~~powershell
$env:npm_config_cache="$PWD\.cache\npm"
$env:NEXT_TELEMETRY_DISABLED="1"
Set-Location web
npm ci
npm run build
npm start -- --hostname 127.0.0.1 --port 3017
~~~

## Verification

Run backend tests at the root. Each API test uses its own temporary SQLite database. Playwright requires the running web app and API, and creates simulated incidents. Use a disposable fleet.

~~~powershell
.runtime\Scripts\python -m pytest -q --cov=agents --cov=app --cov=domain --cov=storage --cov-report=term-missing --cov-report=xml:reports/coverage.xml --junitxml=reports/pytest.xml --cov-fail-under=90
$env:PLAYWRIGHT_BROWSERS_PATH="$PWD\.browsers"
$env:npm_config_cache="$PWD\.cache\npm"
Set-Location web
npm ci
npx playwright install chromium --only-shell
npm run test:e2e
~~~

For direct service checks on a disposable Compose deployment use `docker compose -f compose.yaml -f compose.dev.yaml up -d --build --wait` and run `.runtime\Scripts\python scripts/check_services.py` from the root. The override exposes PostgreSQL and Redis on localhost 5442 and 6389. The check performs five recoveries and inspects the audit table and rate counters. Avoid running npm ci over a live native Next server. Use the already installed modules in that case.

[API reference](docs/API.md) · [Traceability](docs/TRACEABILITY.md) · [Verification artifacts](reports/) · [CI workflow](.github/workflows/verify.yml)

