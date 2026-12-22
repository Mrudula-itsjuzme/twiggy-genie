# Twiggy Genie

Twiggy Genie is an India AI Open 2026 Round 2 AI ordering MVP built with FastAPI, SQLite, MCP Streamable HTTP, React, TypeScript, and Vite.

## Run locally

```powershell
python -m pip install -r requirements.txt
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
python -m uvicorn backend.mcp_server:mcp_app --host 127.0.0.1 --port 8001
Set-Location frontend
npm.cmd install
npm.cmd run dev -- --host 127.0.0.1
```

Open `http://127.0.0.1:5173`. MCP endpoint: `http://127.0.0.1:8001/mcp`. Both require a bearer token obtained from `/auth/login`.

## Demo login

- Email: `demo@twiggy.local`
- Password: `demo123`

Create it with `POST /auth/register` or use the Sign in screen if already seeded.

## Environment

Copy `.env.example` to `.env`. Set `OPENAI_API_KEY` for live LLM chat and `OPENAI_MODEL` for the provider-compatible model. `OPENAI_API_BASE` defaults to OpenAI's compatible endpoint. No provider key means chat returns a clear 503 configuration error.

The chat provider can be selected with `LLM_PROVIDER=groq|gemini|openai`.
Groq and Gemini support OpenAI-compatible tool calling through their official OpenAI-compatible endpoints. Groq is the preferred low-cost default for tool-heavy MVP traffic; Gemini Flash is a compatible fallback. Set only the selected provider key. The chat loop performs dynamic MCP discovery and invokes tools through the official MCP Streamable HTTP client.

## Feature status

- Complete: canonical seed, auth/profile, discovery/menu/search, dietary/allergen/Jain filters, cart ownership, pricing, ETA, confirmed orders, history, closed-restaurant rejection, real MCP tools, streaming chat UI.
- Pending reconciliation: official exact MCP contract beyond the supplied README, live hosted deployment, Playwright browser automation, paid provider credentials, and public hosting.
- Release blockers: no Groq/Gemini/OpenAI credential was available; Vercel CLI was present but no authenticated account/project was available; no hosted persistent database credential was available.

## Tests

```powershell
python -m pytest -q
python evaluator\run_evaluations.py
npm.cmd run build
```

## AI usage log

AI-assisted implementation decisions: Copilot generated and iterated the modular FastAPI/SQLite backend, MCP tool registry, React UI, seed/evaluation scripts, and verification harness. Every financial and authorization invariant is enforced in deterministic backend code, not delegated to the LLM.
