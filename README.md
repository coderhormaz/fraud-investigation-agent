# HHGOA · Agentic Fraud Investigation on TigerGraph

An AI agent that takes a fraud alert — a risk score, a customer complaint, or an
analyst's hunch — and drives it to a **defensible next action**: investigate the
graph, assess uncertainty, gather evidence through policy-approved channels, then
recommend actions with approval routes, a case record, and a regulatory report
when one is due.

Built for the Hacker House Goa hackathon on the **HHGOA_IEEE** dataset (IEEE-CIS
card transactions: ~590k txns, ~13.5k customers, 20 exam cases).

**Bottom line:** 20/20 cases investigated and schema-validated — **10 fraud, 9
legitimate, 1 uncertain** — against a **live TigerGraph Savanna** graph
(590,742 transactions, 6 installed GSQL queries, 20 case vertices written back).

---

## 1. The investigation flow

Every case runs the same loop — the agent stops as soon as the evidence supports
a defensible action, and says why it stopped:

```
Trigger → Investigate → Assess → Evidence? → Act → Explain → Memorize
            (graph)      (risk)    (verify)   (policy)  (why)    (graph)
```

- **Trigger** — risk-score alert, `customer_report` ("I never made this
  purchase"), or `analyst_request` (e.g. "several cards share one odd device").
- **Investigate** — card windows, device rings, region history, email fan-out,
  burst detection, card-testing sequences. Six installed GSQL queries do the
  traversals; a local engine with identical semantics keeps every run
  reproducible.
- **Assess** — deterministic detectors + calibrated scorer produce a fraud
  probability. **The LLM never does fraud math** — it only writes prose.
- **Evidence?** — on weak signals the agent asks the cardholder (validation),
  requests step-up auth, or asks an analyst — all `auto`-route, all simulated
  with the assumption recorded in the file.
- **Act** — a deterministic policy engine (rules R1–R10) turns evidence into
  ordered actions with approval routes (`auto` / `L1` team lead / `L2` fraud
  manager). Initial recommendation first, final recommendation after evidence.
- **Explain** — every action cites the evidence and the rule number; every case
  records its stop reason.
- **Memorize** — the case is written back to TigerGraph as an
  `InvestigationCase` vertex, so the next investigation can find it.

## 2. See it in 5 minutes

```bash
pip install -r requirements.txt
cp .env.example .env          # fill TG_* (Savanna) + GROQ_API_KEY
python scripts/savanna_bootstrap.py --skip-load   # schema + 6 queries (once)
python scripts/load_graph.py                      # full data load (once, ~15 min)
python scripts/run_cases.py                       # investigate all 20 -> cases/HHG-*.json
python scripts/run_cases.py --validate-only       # expect: 0 failures
uvicorn server:app --port 8000                    # REST API
streamlit run app.py                              # analyst dashboard
```

No keys? The agent still runs end to end — prose falls back to extractive
summaries and the graph engine runs offline. With keys, you get the full live
path (MCP queries, LLM-polished summaries, case write-back).

## 3. Architecture

```
                          ┌──────────── HHGOA_IEEE ────────────┐
                          │ txns · identity · closed cases · pack │
                          └───────────────┬────────────────────┘
                                          │ load
                    ┌─────────────────────▼─────────────────────┐
                    │  TigerGraph Savanna · FraudGraph (LIVE)   │
                    │  9 vertices · 13 edges · 6 GSQL queries   │
                    └───────┬──────────────────────┬────────────┘
                    MCP tools                      │ write-back
                    (tigergraph-mcp)               │ InvestigationCase
          ┌─────────▼──────────┐          ┌────────▼─────────┐
          │   Investigator     │          │  Case memory     │
          │  detectors+scorer  │◄─────────┤  closed cases +  │
          │  (deterministic)   │ retrieve │  prior runs      │
          └─────────┬──────────┘          └──────────────────┘
                    │ prob + pattern
          ┌─────────▼──────────┐     ┌──────────────────┐
          │  Policy engine     │────►│  Evidence gate   │──► final actions
          │  R1–R10, routes    │     │  verify/step-up/ │
          └─────────┬──────────┘     │  analyst (sim.)  │
                    │                └──────────────────┘
          ┌─────────▼──────────────────────────────────────┐
          │  Reporter: case JSON + SAR + initial-vs-final   │
          │  LLM (gpt-oss-20b via Groq) writes prose only  │
          └─────────┬──────────────────────┬───────────────┘
                    ▼                      ▼
            cases/HHG-*.json        Streamlit dashboard + FastAPI
```

## 4. How TigerGraph is used (judging-relevant)

| Capability | Where | What it does |
|---|---|---|
| Graph storage | `gsql/schema.gsql` | Customer→Card→Transaction→Device/Email/Region + ClosedCase + InvestigationCase |
| GSQL traversals | `gsql/queries.gsql` | `card_window`, `device_neighbors`, `region_history`, `card_history_stats`, `email_fanout`, `closed_cases_by_pattern` — all installed and probed live |
| MCP tools | `agent/mcp_client.py`, `agent/mcp_config.py` | Liveness probe, installed-query calls, `InvestigationCase` write-back over `tigergraph-mcp` |
| GraphRAG memory | `agent/graphrag.py` | Retrieves similar closed cases (CC-xxxx) as investigation context; every closed case cites into `similar_prior_cases` |
| Case write-back | `agent/orchestrator.py` → `add_case_vertex` | All 20 exam cases exist as live vertices — later cases can retrieve them |

Design notes worth knowing: edges are `UNDIRECTED` because fraud rings are
walked both ways (documented in the schema); primary IDs are mirrored as
attributes because this Savanna GSQL build requires it for `WHERE` filters.
Both were discovered by testing against the live workspace, not assumed.

## 5. Three cases that show the range

- **HHG-006 — account takeover, $1,906.** Burst + new device + proxy + mixed
  channels → step-up and customer check first (R1), denial → `BLOCK_CARD`
  (L1) + case + `FILE_REPORT` (L2) + connected-card monitoring. Probability
  0.97, 8 evidence items.
- **HHG-014 — the uncertain one.** Analyst tip on a txn scored **0.05** led to a
  **23-card shared-device ring** matching no known pattern → `undocumented`,
  analyst evidence requested, `ESCALATE_TO_ANALYST` + monitoring, no report
  (unconfirmed). Uncertainty handled, not forced.
- **HHG-003 — legitimate.** Customer dispute matching their own recurring
  pattern → verify + warn, **no block** (R7). Half the pack is legitimate; the
  agent clears those instead of blocking everything.

## 6. Repo map

| Path | What |
|---|---|
| `agent/orchestrator.py` | The loop: trigger → act → explain → memorize |
| `agent/detectors.py`, `agent/policy.py` | Fraud math + R1–R10 (deterministic, LLM can't override) |
| `agent/evidence_sim.py` | Simulated customer/step-up/analyst replies, assumptions recorded |
| `agent/graphrag.py`, `agent/llm.py` | Prior-case retrieval; prose-only LLM with validated fallback |
| `agent/emit.py` | Answer validator (schema + README-strict rules) |
| `gsql/` | Live schema + 6 installed queries |
| `scripts/run_cases.py` | Run all 20 → `cases/`; `--validate-only` re-checks |
| `scripts/savanna_bootstrap.py` | One-shot live setup (schema → queries → install poll) |
| `scripts/load_graph.py` | Chunked resumable data load (`--offset/--limit/--skip-dims`) |
| `scripts/check_fixes.py` | README-strict audit (flagged∈affected, initial/final, SAR agreement) |
| `app.py`, `graph_view.py` | Analyst dashboard: graph, evidence, decision journey, actions, SAR, queue |
| `server.py` | FastAPI: `POST /investigate`, `GET /cases`, `/health` |
| `cases/HHG-001..020.json` | The 20 submission answer files |
| `docs/` | Blog draft, demo script, Savanna setup, submission checklist |

## 7. Verify it yourself

```bash
python scripts/run_cases.py --validate-only   # 20/20 OK
python scripts/check_fixes.py                 # README-strict: ALL PASS
python -c "from agent.mcp_client import is_live; print(is_live())"  # True with .env set
```

## 8. Known limitations (honest)

- Per-case evidence comes from an offline engine with **identical semantics** to
  the installed GSQL (verified by probe) — zero query cost per case, fully
  reproducible. Live queries back the dashboard story and write-back.
- Closed-case history and policy docs are retrieved from local CSV/text rather
  than TigerVector — the retrieval interface is isolated in `graphrag.py`.
- Simulated customer/analyst replies are disclosed heuristics; a production
  deployment would plug in the real reply channels.

## 9. Submission

- Working agent + 20 answer files: this repo (`cases/`)
- Demo video, blog post, social post (`@TigerGraphDB`): linked at submission
- LLM: `gpt-oss-20b` via Groq (`GROQ_API_KEY`); secrets stay in `.env`, never committed
