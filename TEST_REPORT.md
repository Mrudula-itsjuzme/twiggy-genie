# Test Report

Verified on branch `main` (base commit `d79b6a0`, with local backend/MCP/evaluator fixes applied). No frontend files or `data/*.json` files were modified.

## Summary (before vs. after)

| Suite | Before (`d79b6a0`) | After | Notes |
|---|---:|---:|---|
| Full `pytest` | 99 passed, 1 failed (`tests/test_mcp.py`) | **133 passed, 0 failed, 0 skipped** (1 warning, 13.60s) | Single clean invocation `python -m pytest -q`; includes safety/proposal/consent/evaluator negative controls, cross-user proposal denial, exact Decimal math, corrupt allergen fail-closed, cross-process WAL restart persistence, and MCP SDK test |
| `tests/test_mcp.py` | Failed (required pre-running ports 8000/8001) | **Passed inside full suite** | Self-contained ephemeral server; verifies 401 unauth/bad token, SDK `initialize`, `list_tools`, `search_dishes`, and `place_order` proposal guard |
| Frontend compatibility build | — | **Passed** (`753ms`) | `npm.cmd --prefix frontend run build` (`tsc -b && vite build`); no UI changes |
| Deterministic evaluator (`evaluator/run_evaluations.py`) | 40/40 (vacuous/hardcoded checks) | **34/34 applicable passed** (6 marked `requires_live_llm`, total 85.0% incl. live-only) | Removed all hardcoded `True` checks, empty-list vacuous passes, and per-item `max_total`; checks full total incl. ₹40 delivery + 5% tax |
| Live LLM + MCP evaluator (`evaluator/live_evaluations.py`) | 0/40 (`blocked_missing_llm_credentials`) | **0/40** (`blocked_server_unreachable` in sandbox / no LLM key configured) | Rebuilt with remote `/health` check and strict structured checks on tool results, IDs, allergens, diet, total, and injection resistance |

## Evidence files

- `evaluator/report.json` — deterministic backend invariants per intent (all 40 preserved independently, including duplicates)
- `evaluator/live_report.json` — honest live run status (0 verified live passes)

## Known blockers & gaps

- **Live LLM credentials absent:** `GROQ_API_KEY`, `GEMINI_API_KEY`, `GOOGLE_API_KEY`, `OPENAI_API_KEY`, and `LLM_API_KEY` are all unset, and no `.env` file exists. `/chat` streaming loop is hardened and ready for live verification once a key is provided.
- **Official brief gaps:** `dataset_tmp/twiggy_genie_v1/README.md` does not specify exact tax rate (5% assumed), delivery fee (₹40 assumed), travel speed (24 km/h assumed), or exact REST/MCP schemas.
- **Release gates:** Hosted durable DB (PostgreSQL or persistent volume instead of serverless `/tmp`) and Vercel `buildCommand` / Root Directory mismatch (`cd: frontend: No such file or directory` on `d79b6a0`) remain open.
