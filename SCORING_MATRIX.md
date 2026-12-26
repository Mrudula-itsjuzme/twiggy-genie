# Requirement-to-evidence scoring matrix

Only verified evidence counts. No official scoring rubric beyond `dataset_tmp/twiggy_genie_v1/README.md` and `data/intents.json` was supplied in the repository; no bonus criterion is invented.

| Area | Implementation | Verified Evidence | Status |
|---|---|---|---|
| Official dataset integrity | `backend/seed.py`, `data/*.json` | 120 restaurants (111 open, 9 closed), 3,000 dishes, 40 intents; SHA-256 matches `dataset_tmp/twiggy_genie_v1/` | Done (local) |
| Auth & profile | `/auth/register`, `/auth/login`, `/profile`, `/users/me` | `PUT /profile` returns updated row; bearer isolation verified | Done (local) |
| Restaurant/menu/search | `/restaurants`, `/restaurants/{id}/menu`, `/dishes/search` | Case-insensitive city/cuisine/query filters, `open_only`, diet/allergen filtering | Done (local) |
| Dietary & allergen enforcement | `backend/commerce.py`, `backend/mcp_server.py` | Canonicalized allergens, unknown allergen fail-closed, enforced on search, menu, `add_to_cart`, proposal, and checkout | Done (local) |
| Delivery ETA & pricing | `backend/commerce.py` | Exact `Decimal` math (₹40 delivery, 5% tax — MVP assumptions); Haversine + prep (24 km/h — MVP assumption) | Done (local) |
| Server-owned checkout proposals | `checkout_proposals` table, `/checkout/proposal`, `/checkout/confirm` | Immutable snapshot, 10-min expiry, cart/address invalidation, > ₹2,000 high-value confirmation, idempotent replay | Done (local) |
| Order atomicity & cancellation | `BEGIN IMMEDIATE`, WAL mode, `VALID_TRANSITIONS` | Concurrent 4-thread proposal confirm creates exactly 1 order; cross-user denied; invalid transitions rejected | Done (local) |
| Explicit consent & injection guard | `is_explicit_checkout_consent`, `is_explicit_high_value_consent` | Rejects negations, quotes, questions, hypotheticals, and prompt injections (`R007`, `R023`, `R058`, `R077`, `R118`) | Done (local) |
| MCP Streamable HTTP | `backend/mcp_server.py`, mounted at `/mcp` | Self-contained `test_mcp.py`: 401 unauth/bad-token, SDK initialize, `list_tools`, profile-enforced `search_dishes`, proposal guard | Done (local) |
| SSE streaming & conversation continuity | `backend/main.py` `/chat`, `/conversations` | `conversation_id` emitted in `done` event; bounded loop (8 steps, 75s), output cap, allowlist, sanitized errors, cross-user privacy tested | Code hardened; live LLM run blocked |
| Deterministic official intents | `evaluator/run_evaluations.py` | 34/34 deterministic-applicable invariants pass; 6 ambiguous clarification cases marked `requires_live_llm` (not faked) | Done (backend invariants only) |
| Live LLM + MCP official intents | `evaluator/live_evaluations.py` | 0/40 verified (`blocked_server_unreachable` / no LLM key configured) | **Blocked (credentials)** |
| Hosted persistent database | Local SQLite WAL + Docker volume | Not durable on serverless `/tmp`; requires PostgreSQL or persistent volume service | **Blocked (hosting/DB config)** |
| Public deployment (Vercel) | `vercel.json`, `api/index.py` | Last remote `d79b6a0` ERROR: `cd: frontend: No such file or directory`; public alias stale on `f837885` | **Blocked (release gate)** |
| Frontend UI | Unchanged in this pass | Out of scope per instructions | Preserved |

## Honest completion estimate

- **Backend / safety / MCP / deterministic evaluation:** 11 / 11 applicable rows verified locally (100% of provider-independent backend scope).
- **Overall competition readiness (including live LLM, durable hosted DB, and public deployment):** 11 / 14 rows verified (**~79% done, ~21% remaining** across credentialed live 40/40 evals, hosted DB persistence, and Vercel Root Directory deployment gate).
