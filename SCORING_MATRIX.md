# Requirement-to-evidence scoring matrix

| Area | Implementation evidence | Test evidence | Deployment/evidence status |
|---|---|---|---|
| Official dataset | `backend/seed.py`, `data/*.json` | 120 restaurants and 3000 dishes preserved | Complete locally |
| Auth/profile | `/auth/register`, `/auth/login`, `/profile` | Core and adversarial auth tests | API complete; public deployment blocked |
| Restaurant/menu/search | `/restaurants`, `/restaurants/{id}/menu`, `/dishes/search` | 40 deterministic intents; filtering tests | Complete locally |
| Allergens/diet/Jain/budget/spice | Shared commerce service | 88 adversarial cases plus 9 core cases | Complete locally |
| Delivery ETA | Haversine plus preparation time | Commerce tests and real geocode check | Complete locally |
| Real addresses | Nominatim geocode plus city fallback | Live geocode smoke test | Complete locally |
| Cart | Versioned cart, ownership, quantities | Cross-user, malformed, concurrency tests | Complete locally |
| Confirmation/idempotency | Backend confirmation, idempotency table, cart version | Concurrent duplicate and stale-cart tests | Complete locally |
| Orders/history/cancellation/tracking | REST and MCP tools | Core and negative-control tests | Complete locally |
| MCP | Official SDK Streamable HTTP | Independent MCP client initialization/discovery/invocation | Complete at port 8000 and standalone port 8001 |
| Live AI providers | Groq/Gemini/OpenAI compatible chat | Live runner exists and reports credentials blocked | No provider credential observed |
| Persistent conversations | SQLite conversation tables and owned history endpoints | Implementation complete; live no-key test intentionally returns 503 | Persistence unverified across public restart |
| Frontend | React/Tailwind-free custom responsive UI | Browser QA at 390, 768, 1280, 1440, 1920 | Complete locally |
| Official live 40 intents | Genuine runner sends chat to live `/chat` and MCP pipeline | Currently 0/40 due missing credential | Not claimed |
| Deterministic official 40 intents | `evaluator/run_evaluations.py` | 40/40 passed | Clearly labeled deterministic, not live |
| Public deployment | Vercel config and API entrypoint | Vercel CLI present; no authenticated account/project | Blocked |
| Public persistent database | Docker volume; SQLite | Docker config present | Public persistence blocked by no hosted database credential |

## Rubric assessment

Only implemented and deployed requirements receive marks in this matrix. The official full brief/rubric text was not supplied in the environment. No bonus criterion is inferred or fabricated.
