# Twiggy Genie

Twiggy Genie is an India AI Open 2026 Round 2 AI food-ordering MVP built with FastAPI, SQLite (WAL mode), MCP Streamable HTTP, React, TypeScript, and Vite.

> **Simulation notice:** All restaurants, dishes, prices, and orders are simulated competition data. No real restaurant orders or payments are ever sent.

## Run locally

```powershell
python -m pip install -r requirements.txt
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
python -m uvicorn backend.mcp_server:mcp_app --host 127.0.0.1 --port 8001
Set-Location frontend
npm.cmd install
npm.cmd run dev -- --host 127.0.0.1
```

Open `http://127.0.0.1:5173`. MCP endpoint: `http://127.0.0.1:8001/mcp` (standalone) or `http://127.0.0.1:8000/mcp` (combined ASGI mount). Protected endpoints and MCP tools require a bearer token obtained from `/auth/register` or `/auth/login`.

## Environment variables

Copy `.env.example` to `.env`. Never commit `.env` or secret values.

- **LLM provider selection:** `LLM_PROVIDER` (`groq`, `gemini`, or `openai`)
- **Provider credentials (set one):** `GROQ_API_KEY`, `GEMINI_API_KEY` (or `GOOGLE_API_KEY`), or `OPENAI_API_KEY` (fallback: `LLM_API_KEY`)
- **Optional overrides:** `GROQ_MODEL`, `GROQ_API_BASE`, `GEMINI_MODEL`, `GEMINI_API_BASE`, `OPENAI_MODEL`, `OPENAI_API_BASE`
- **MCP & storage:** `MCP_URL` (default `http://127.0.0.1:8001/mcp`), `TWIGGY_DB_PATH` (default `twiggy.db`)
- **Security & limits:** `CORS_ORIGINS` (default `http://127.0.0.1:5173,http://localhost:5173`), `CHAT_RATE_LIMIT`, `AUTH_RATE_LIMIT`
- **Evaluator:** `TWIGGY_API_URL` (default `http://127.0.0.1:8000`)

`GET /health` reports `llm_configured` (boolean), `llm_provider`, and `llm_model` without exposing secrets. When no LLM credential is configured, `/chat` returns HTTP `503`.

## Order safety & checkout flow

- **Authenticated profile enforcement:** Dietary (`veg`, `jain`, `egg`) and canonicalized allergen restrictions (`peanut`, `tree_nut`, `dairy`, `gluten`, `soy`, `shellfish`, `egg`) are enforced in backend search, menu, `add_to_cart`, checkout proposal, and order placement. Unknown/malformed allergen metadata fails closed.
- **Server-owned checkout proposals:** `POST /checkout/proposal` (or MCP `create_checkout_proposal`) captures an immutable snapshot of cart items, cart version, restaurant, delivery address/coordinates, ETA, and exact Decimal pricing (₹40 delivery fee + 5% tax, MVP assumptions).
- **Explicit confirmation & high-value guard:** `POST /checkout/confirm` binds confirmation to a specific pending, non-expired `proposal_id` and stable `idempotency_key`. Orders exceeding ₹2,000 require `confirm_high_value=true`. Chat confirmation rejects negations, questions, quoted text, hypotheticals, and prompt injections.
- **Atomic persistence:** Cart mutations, proposals, order creation, idempotency keys, and status transitions run inside SQLite `BEGIN IMMEDIATE` transactions with WAL mode.

## Tests & evaluation

```powershell
python -m pytest -q
python evaluator\run_evaluations.py
python evaluator\live_evaluations.py
```

Deterministic backend invariants (`evaluator/report.json`) and live LLM + MCP intent evaluations (`evaluator/live_report.json`) are reported separately. `data/intents.json` is never modified.

## Known limitations & deployment gates

- **Live LLM credentials:** No Groq, Gemini, or OpenAI key is configured in this environment, so live end-to-end `/chat` + MCP intent passes remain `0/40`.
- **Hosted persistence:** SQLite in the repo directory is for local development and single-host Docker volume (`twiggy-data`). Serverless filesystems (e.g. Vercel `/tmp`) are not durable shared databases; hosted multi-worker deployments require PostgreSQL or a persistent volume service.
- **Vercel build gate:** Latest remote deployment on `d79b6a0` failed with `cd: frontend: No such file or directory` from `vercel.json` `buildCommand` (`cd frontend && npm ci && npm run build`) mismatching the project Root Directory configuration. Verify Vercel Root Directory before re-deploying.
- **Official brief:** `dataset_tmp/twiggy_genie_v1/README.md` specifies dataset shape, ETA concept, closed-restaurant refusal, prompt-injection handling, and eval expectations, but does not specify exact tax/delivery fee/travel speed or REST/MCP schemas.
