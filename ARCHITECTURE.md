# Architecture

```text
React/Vite UI ──REST/SSE──> FastAPI commerce + Genie
                                   │
                                   ├── shared commerce services ──> SQLite
                                   └── MCP tool registry ─────────> MCP Streamable HTTP
```

FastAPI owns authentication, API validation, cart/order invariants, and SSE chat. Commerce functions are shared by REST and MCP. MCP runs on its own Streamable HTTP process and validates the same bearer tokens.

## Data model

`users`, `restaurants`, `dishes`, `carts`, `cart_items`, `orders`, `order_items`. Restaurant and dish IDs preserve `R001-R120` and `D0001-D3000`.

## Trade-offs

SQLite provides zero-setup persistence for the MVP and official data. It can be replaced via `TWIGGY_DB_PATH`; production scale would move to PostgreSQL. Delivery ETA uses Haversine travel at a fixed 24 km/h urban average plus dish preparation time. The LLM uses provider-compatible Chat Completions tool calling and never relaxes backend constraints.
