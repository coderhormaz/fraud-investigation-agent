# Savanna setup (manual, ~20 min — browser signup can't be automated)

TigerGraph Savanna needs an interactive account, so do this once in your browser:

## 1. Create the workspace
1. Go to https://savanna.tgcloud.io and sign up (free tier is enough).
2. Create a workspace (any cloud region close to you). Wait for status **Ready**.
3. **Enable auto-stop and auto-start** (workspace settings) — required by the hackathon; also saves credits.
4. Note the connection details: host URL (looks like `https://<name>.i.tgcloud.io`),
   username (`tigergraph`), and password. Optional: generate an API token instead.

## 2. Point the agent at it
Fill these in `.env` (never commit it):
```
TG_HOST=https://<your-workspace>.i.tgcloud.io
TG_GRAPHNAME=FraudGraph
TG_USERNAME=tigergraph
TG_PASSWORD=<your password>
TG_RESTPP_PORT=443
TG_GS_PORT=443
TG_TGCLOUD=true
```

## 3. One-shot bootstrap (automatic)
```bash
python scripts/savanna_bootstrap.py --limit 10000  # smoke test: schema + queries + 10k txns
python scripts/savanna_bootstrap.py              # full load (~590k txns, chunked)
```
This creates `FraudGraph`, all vertices/edges from `gsql/schema.gsql`, installs
the 6 queries from `gsql/queries.gsql`, then loads every CSV. Re-run any time —
existing objects are skipped.
Manual fallback: paste the two `.gsql` files into Savanna's GSQL console, then
`python scripts/load_graph.py`.

## 5. Verify live MCP
```bash
python -c "import sys; sys.path.insert(0,'.'); from agent.mcp_client import is_live; print('LIVE' if is_live() else 'OFFLINE')"
tigergraph-mcp --allowed-tools schema,query,vector,discovery,utility
```
`LIVE` means the orchestrator's liveness probe, installed-query calls, vector
search, and `InvestigationCase` write-back all execute against Savanna. Re-run
`python scripts/run_cases.py` afterwards so `tool_calls` reflect real MCP calls.

## 6. Deploy the demo (optional, Vercel CLI is installed)
`server.py` is a plain FastAPI app — deploy with `vercel` (add a `vercel.json`
pointing at it) for the demo video's live API. Keep `API_KEY` set in Vercel env vars.
