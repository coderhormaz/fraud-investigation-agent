# Building an Agentic Fraud Investigator on TigerGraph (HHGOA)

Fraud analysts drown in alerts, and risk scores lie. For the Hacker House Goa
hackathon we built an AI agent that takes a fraud alert — a risk score, a
customer complaint, or an analyst's hunch — and drives it to a defensible next
action, on a live TigerGraph Savanna workspace. Demo video: [LINK]. Code:
[LINK].

## What we built

An investigation agent over the HHGOA_IEEE dataset (IEEE-CIS card transactions:
590,742 transactions, ~13,500 customers, 5,565 closed investigations, 20 exam
cases). Given one alert it runs trigger → investigate → assess → evidence →
act → explain → memorize, and emits a per-case answer file: the internal case
record (verdict, pattern, evidence, exposure, prior cases used), a suspicious
activity report when policy demands one, and the next-best action **before and
after** any requested evidence, each with its approval route (`auto` / L1 /
`L2`). Final tally: **10 fraud, 9 legitimate, 1 uncertain — 20/20
schema-validated**, with 7 SARs filed.

Two cases show the range. **HHG-006**: a $482 customer dispute unfolds into an
account takeover ($1,906, probability 0.97) — step-up and verification first,
then block + case + report + connected-card monitoring after the denial.
**HHG-014**: a transaction scored **0.05** that an analyst found odd leads
across the graph to a **23-card shared-device ring** matching no known pattern
— so the agent calls it `undocumented`, confirms the ring with the analyst,
escalates, and files nothing. Restraint under uncertainty is a feature.

## Architecture

Trigger → Investigator (card windows, device rings, region history, email
fan-out, burst and card-testing detectors) → calibrated scorer → policy engine
(R1–R10, vetoes illegal blocks) → evidence gate (customer validation, step-up
auth, analyst info — simulated with stated assumptions) → reporter (case JSON +
SAR narrative + initial-vs-final actions) → write-back to TigerGraph as case
memory. A Streamlit dashboard (graph, evidence, decision journey, actions, SAR,
20-case queue) and a FastAPI service (`POST /investigate`, `GET /cases`) sit on
top. The LLM (`gpt-oss-20b` via Groq) **writes prose only** — every fraud
number comes from deterministic code, and every LLM sentence is validated
(length, verdict-consistency) with an extractive fallback.

## How TigerGraph is used

- **Graph + schema** (`gsql/schema.gsql`): Customer→Card→Transaction→Device /
  Email / Region, plus ClosedCase and InvestigationCase vertices — 590k
  transactions and 14,893 cards loaded into Savanna.
- **GSQL** (`gsql/queries.gsql`): six installed queries — card windows, device
  neighbors, region history, card baselines, email fan-out, closed cases by
  pattern. All six compile and answer live.
- **MCP** (`tigergraph-mcp`): the agent's tool interface — liveness probe,
  installed-query calls, and `InvestigationCase` write-back. All 20 exam cases
  exist as live vertices.
- **GraphRAG memory** (`agent/graphrag.py`): similar closed cases retrieved per
  investigation and cited in `similar_prior_cases`; each finished case carries
  a graph snapshot so the UI renders its network with zero data access.

## The agentic capabilities we implemented

Multi-stage orchestration with a tool budget; uncertainty-driven evidence
requests (weak signals must verify before any block, R1); recommendations that
update as evidence arrives (initial vs final, with `what_changed`); stopping
rules (decide at p ≤ 0.15 / ≥ 0.85 with corroboration, or when verification
settles it); deterministic policy guardrails the LLM cannot override; and full
explainability — every claim cites a graph query, document, or response, and
every action cites its rule. A strict self-audit (`scripts/check_fixes.py`)
enforces what the schema validator doesn't: flagged txn in the episode,
final-equals-initial when nothing was requested, SAR/file agreement.

## What we learned

- **Risk scores mislead.** Most >0.7 alerts in the pack were legitimate travel
  or recurring charges; some fraud scored near zero (HHG-014: 0.05). Scores
  are triggers, never verdicts.
- **The graph is the detector.** No single-transaction feature finds a 23-card
  device ring — only traversal does. Common email domains and generic devices
  cause false rings; denylists plus ≥3-card thresholds fixed ours.
- **Small LLMs excel at prose and fail at math.** gpt-oss-20b writes good SAR
  narratives but can't be trusted with probabilities — hence the
  code-decides, LLM-narrates split, with validation on every generated sentence.
- **The live workspace teaches.** Our Savanna build rejected `<-()` reverse
  hops, so traversal edges are undirected (documented); its GSQL requires
  primary IDs mirrored as attributes for `WHERE` filters; installs are async
  (~1 min/query). All three were found by testing, not assumed.
- **Spec-compliance is a feature.** Legitimate verdicts must zero exposure and
  clear ring links; uncertain ones must escalate, not guess. The strict audit
  caught four violations our schema validator missed.

## What we'd improve with more time

Native TigerVector retrieval over closed cases, policy text, and regulatory
docs (today retrieval is keyword-based over local files); analyst-in-the-loop
dashboard approvals for L1/L2 actions; connected-component ring clustering
across cases instead of per-case fan-out; CASE_* edge write-back (vertices only
today) so memory is traversable as well as retrievable; and calibration tuning
of the scorer against the closed-case set.
