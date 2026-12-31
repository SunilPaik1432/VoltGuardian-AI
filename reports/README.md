# Verification record

| Check | Result | Evidence |
|---|---|---|
| Backend | 24 passed. 390 of 403 statements covered (96.77%). | [Pytest](pytest.xml), [coverage](coverage.xml), [terminal output](backend.txt) |
| Next.js production | Compiled and served locally | [Build](frontend.txt), [overview](overview.png) |
| Playwright Chromium | 3 passed, covering multi-role recovery and report export, mobile routing and rejected login | [Browser output](playwright.txt) |
| Standalone PostgreSQL 16 | Five end-to-end simulated fault recoveries, 8 audit events per case, early closure denied | [PostgreSQL](postgres.txt) |
| Native API plus Docker PostgreSQL and Redis | Five recoveries, login counters and audit trigger verified | [Service test](services.txt) |
| Docker Compose | Configuration validated. See build scope and status. | [Docker](docker.txt) |

Browser tests used the native application with SQLite. Database checks exercised the HTTP service separately. The browser tests preceded the structured-label update to the optional reviewer. The offline demo replays exported audit events from simulated case 7. It does not require an active server.

**Live inference.** [Ollama results](ollama.txt) record two local Qwen 2.5 3B runs. Three labels matched the rules on the first pass and four on the second. The remaining cases used deterministic fallback. All five rule diagnoses matched their scenarios. This small simulation does not establish model accuracy.

The database and Redis containers were verified with a native API. The combined Docker application image build did not finish on this machine. Use the native launcher for an interactive review. There is no claim of a hosted CI run, physical intervention or production deployment.
 
[Clean launch and account checks](startup.txt) cover Start-Local.cmd from an extracted archive with a new SQLite database and the existing dependency folders and production build. Dependency installation from scratch was not repeated.
