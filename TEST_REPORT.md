# Test report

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
