# Requirements checklist

| Requirement | Implementation | Verification |
|---|---|---|
| Canonical 120/3000/40 dataset | `backend/seed.py`, `data/*.json` | `test_seed_counts` |
| Auth/profile | `/auth/register`, `/auth/login`, `/profile` | `test_auth_profile_cart_and_confirmation` |
| Restaurant/menu/search | `/restaurants`, `/menu`, `/dishes/search` | REST smoke tests |
| Dietary/allergen/Jain/budget/spice | Commerce filters | Intent evaluator |
| ETA | Haversine + prep | `/delivery/eta` |
| Cart/pricing/orders/history | Cart/order tables and REST/MCP tools | Complete authenticated journey |
| Closed restaurants | Backend `is_open` check | `test_closed_restaurant_rejected` |
| Confirmation | `confirmed: true` required | Rejected unconfirmed 409 |
| MCP Streamable HTTP | Official SDK, 11 tools, bearer auth | Real MCP client script |
| LLM + SSE chat | OpenAI-compatible Chat Completions, tool loop | Live key required |
| Frontend | React auth/chat/cart responsive UI | Vite production build |
| Evaluations | 40 intents | `evaluator/report.json` |

Official README did not provide exact REST routes or MCP tool contracts; the implementation exposes conventional comprehensive aliases and records this reconciliation as a known limitation.
