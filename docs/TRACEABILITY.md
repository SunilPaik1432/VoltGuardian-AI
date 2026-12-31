# Requirements and verification map

| Capability | Implementation | Evidence or repeatable check |
|---|---|---|
| Five fault scenarios and telemetry | agents.py simulate and domain.py report | tests/test_agents.py and scripts/check_services.py |
| LangGraph diagnosis, confidence and safety | agents.py diagnostics, review and policy nodes | classification, malformed reading and model rejection tests |
| Optional local inference | agents.py HTTP reviewer | mocked responses and timeout tests, optional README setup for a real model |
| Partner support and escalation | domain.py transition, web/app/detail.tsx | full recovery integration test and Playwright dispatch |
| Driver continuity | agents.py routes, web/app/network.tsx | distance and inventory test, mobile Playwright scenario |
| Verification and human approval | domain.py transition, agents.py verify | stale recovery, relapse, cross-role and closure tests |
| Persistent state and audit | migrations/001.sql and storage.py | migration replay, update/delete rejection and service check |
| Idempotency, retries and concurrency | storage.py command, web/app/api.ts | test_race_and_retry, test_retry_transient |
| Authentication and validation | app.py, domain.py request models | test_auth_validation, failed login browser test |
| Rate limits and outage fallback | app.py limit | test_cache_fallback and scripts/check_services.py |
| Real-time notifications | app.py /ws and web/app/page.tsx | test_notifications and live admin view during Playwright dispatch |
| Responsive dashboard, console and analytics | web/app, local fonts and schematic map | browser tests, recording walkthrough, downloaded JSON assertions |
| Delivery | Dockerfiles, Compose, .github/workflows/verify.yml | local reports, repeatable commands in README |

The matrix links checks to source. Only files in reports document executed runs. CI configuration alone does not establish a hosted run.

