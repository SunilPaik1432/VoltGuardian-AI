# Two-minute recording guide

Prepare three browser profiles at http://127.0.0.1:3017. Sign into partner, admin and tech1. Keep the admin Incidents view visible beside the partner window. Start with one available site and two seeded incidents. Use only simulated evidence.

| Time | On screen | Narration |
|---|---|---|
| 0–15 s | Show Overview and Stations | “This is a simulated Pune network. We follow one site from first report until verified recovery.” |
| 15–35 s | As partner choose Simulate fault, an online site, Overheating and Report fault | “The station immediately leaves routing. Thermal evidence takes precedence over the simultaneous loss of charging output.” |
| 35–50 s | Inspect checks, Confirm checks and show nearby alternatives | “The partner sees approved remote actions. The routing agent excludes empty and unhealthy sites and accounts for distance and inventory.” |
| 50–65 s | Switch to the already open admin console. Select the new incident and assign tech1 | “The live queue updates without reloading. A human approves dispatch.” |
| 65–95 s | As tech1 choose Start repair. Enter “Simulated thermal inspection and load test completed”. Record repair. Capture Healthy, Overheating, Healthy | “Evidence alone cannot reopen the site. A relapse resets the healthy sequence.” |
| 95–110 s | Capture Healthy again. Show verified status and switch to admin | “Two consecutive readings pass. The assigned technician cannot authorize reopening.” |
| 110–120 s | Close incident, show the refreshed station and download the Analytics recovery report | “The administrator returns the station to service. The timeline and downtime remain available for review.” |

If Ollama is disabled, describe the deterministic rules shown on screen. Do not claim live hardware or measured downtime savings.

