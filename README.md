# TigerGraph Agentic Fraud Investigation — HHGOA

AI agent that investigates card fraud from trigger → evidence → policy-gated next-best-action, with case memory. Built for the Hacker House Goa hackathon (IEEE-CIS dataset, 590k txns, 20 exam cases).

## Quickstart

```bash
pip install -r requirements.txt
cp .env.example .env   # fill TG_* (Savanna) + GROQ_API_KEY
python scripts/load_graph.py --dry-run   # verify indexes (live load needs Savanna)
python scripts/run_cases.py              # investigates all 20 -> cases/HHG-*.json
uvicorn server:app --port 8000           # REST API
streamlit run app.py                     # analyst dashboard
```

## How it works

| Stage | Where | Notes |
|---|---|---|
| Graph schema + 6 GSQL queries | `gsql/schema.gsql`, `gsql/queries.gsql` | Customer→Card→Transaction→Device/Email/Region; card_window, device_neighbors, region_history, email_fanout… |
| Offline graph engine (mirrors GSQL) | `agent/store.py` | Slim indexed scan of 590k txns; identical semantics so agent runs with/without live TigerGraph |
| Detectors + calibrated scorer | `agent/detectors.py` | R5 card-testing, 48h bursts, new-device/proxy, out-of-region, ATO; LLM never does fraud math |
| Policy engine (R1–R10) | `agent/policy.py` | Deterministic; LLM proposes, engine vetoes illegal blocks; exact action/route names |
| Evidence simulation | `agent/evidence_sim.py` | customer_validation / step_up_auth / analyst_info with stated assumptions |
| GraphRAG memory | `agent/graphrag.py` | Retrieves similar closed cases (CC-xxxx) + policy snippets; TigerVector-ready via MCP |
| Orchestrator | `agent/orchestrator.py` | Trigger→Investigate→Assess→Evidence?→Act→Explain→Memorize; emits README-exact JSON |
| Memory record extras | `agent/orchestrator.py` → `graph_snapshot`, `policy_trace`, `initial_probability` | Each memorized case carries its own UI-ready investigation graph, the cited R-policies, and the pre-verification score (validator-checked, additive keys) |
| Dashboard | `app.py` + `graph_view.py` (zero extra deps) | Light/dark follows the OS; tabs Graph (SVG case network + exposure timeline), Evidence, Decision (p₀→p journey + policy strip), Next-best action, SAR, Queue (20-case triage table, click-to-open) |
| LLM (prose only) | `agent/llm.py` | gpt-oss-20b via Groq; summaries + SAR narratives; extractive fallback offline |

LLM: `gpt-oss-20b` on Groq (`GROQ_API_KEY`). Without a key the agent still runs fully — prose falls back to extractive summaries.

## Results

`cases/HHG-001..020.json` — all 20 validate against the answer schema: 9 legitimate, 10 fraud, 1 uncertain (HHG-014 shared-device ring → R9 escalated). Verdicts, patterns, exposures, initial vs final actions, SARs included.
