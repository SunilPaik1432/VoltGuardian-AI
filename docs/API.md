# Local API

Base URL `http://127.0.0.1:8017`. The live OpenAPI schema is at [/openapi.json](http://127.0.0.1:8017/openapi.json). Requests and responses use JSON. Timestamps are ISO 8601 UTC.

POST /login accepts `{"username":"partner","password":"VoltDemo!42"}`. Use the returned token as `Authorization: Bearer <token>` for protected HTTP calls. Tokens expire after one hour. Supply an `Idempotency-Key` header containing a fresh UUID on every mutation except login. Retry with the same key and body after a lost response. Changing actor, payload, target or action under an existing key returns 409.

| Method and path | Body or response | Access |
|---|---|---|
| GET /health | revision and simulated flag | public |
| GET /state | stations, incidents, technicians and simulated flag | all authenticated accounts |
| POST /report | `{"station_id":3,"fault":"battery"}` | admin or partner |
| POST /incidents/{id}/check | `{}` | partner or admin, once before assignment |
| POST /incidents/{id}/assign | `{"technician":"tech1"}` | admin, reported only |
| POST /incidents/{id}/start | `{}` | assigned technician |
| POST /incidents/{id}/repair | `{"evidence":"Simulated module inspection completed"}` | assigned technician after start |
| POST /incidents/{id}/sample | `{"fault":"healthy"}` | assigned technician or admin after repair |
| POST /incidents/{id}/close | `{}` | admin, verified and latest reading under 10 minutes old |

Faults are charger, power, battery, connectivity and overheating. Only sample accepts healthy. Evidence is 15–500 characters and at least three words. Extra fields are rejected. Commands return the incident id and status. Fetch state for the resulting timeline, latest telemetry, verification samples, alternatives, SLA breach flag and downtime in seconds. Driver responses omit private notes and events by returning empty values.

Connect to `ws://127.0.0.1:8017/ws` with an allowed browser Origin. Send the raw token as the first text frame within five seconds. The server sends a revision object immediately and after changes. Refetch state after each revision. Reconnect after disconnect and log in again after expiry.

HTTP failures use detail messages. 401 indicates an invalid session, 403 denied authority, 404 missing record, 409 conflicting state, 422 invalid input and 429 exhausted rate limits. Default per-IP budgets per fixed minute are 20 logins and 300 protected HTTP requests. Redis failure degrades to per-process budgets.

