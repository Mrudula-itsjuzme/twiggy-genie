# Test report

## Evidence split

- **Deterministic official intents:** `python evaluator/run_evaluations.py` — 40/40 passed.
- **Live LLM + MCP official intents:** `python evaluator/live_evaluations.py` — blocked with `blocked_missing_llm_credentials`; 0 scenarios claimed as live passes.
- **Pytest:** 9/9 passed, including cross-user isolation, malformed requests, duplicate confirmation, concurrent confirmation, cancellation, and real MCP discovery.
- No hardcoded or mocked responses were used for the live runner.

## Real runtime checks

- Health: pass
- Restaurant discovery: pass
- Auth registration/login: pass
- Cart add/address: pass
- Unconfirmed order refusal: pass (409)
- Confirmed order placement: pass
- MCP initialization/discovery/invocation: pass
- Frontend production build: pass
- Automated evaluator: see `evaluator/report.json`

## Known limitations

- Live LLM chat requires `OPENAI_API_KEY`.
- Deployment hosting credentials/provider were not provided.
- Official README supplies data/evaluation expectations but no detailed endpoint/tool specification; conventional contracts are used until reconciled.
- **Full pytest:** 100/100 passed.
- **Adversarial-only pytest:** 91/91 passed.
