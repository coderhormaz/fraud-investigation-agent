# Building an Agentic Fraud Investigator on TigerGraph (HHGOA)

## What we built
An agent that takes a fraud alert — risk score, customer complaint, or analyst hunch — and drives it to a defensible next action: investigate the graph, assess uncertainty, ask for evidence through policy-approved channels, then recommend (initial vs final) actions with approval routes, a case record, and a SAR when the policy demands one.

## Architecture
Trigger → Investigator (6 GSQL queries: card windows, device rings, region history, email fan-out) → deterministic detectors + calibrated scorer → policy engine (R1–R10, vetoes illegal blocks) → evidence gate (verify/step-up/analyst, simulated with stated assumptions) → reporter (case + SAR + actions) → write-back to TigerGraph as case memory.

## How TigerGraph is used
Graph + GSQL for traversals (burst detection, shared-device rings like HHG-014's 23-card ring), TigerVector for GraphRAG over 5,565 closed cases + policy + FinCEN docs, MCP (`tigergraph-mcp`) as the agent's tool interface, and `InvestigationCase` vertices so each closed case becomes retrievable memory for the next investigation.

## Agentic capabilities
Multi-stage orchestration with tool budget, uncertainty-driven evidence requests, initial→final recommendation updates, stopping rules (prob ≥0.85/≤0.15 with 2+ evidences, or verification settles), deterministic policy guardrails, and full explainability (every claim cites graph query / document / customer response + rule number).

## What we learned
Risk scores mislead (most >0.7 alerts were legitimate travel/recurring charges); common email domains and generic devices cause false rings — denylists + ≥3-card thresholds fixed it; small LLMs (gpt-oss-20b) excel at prose but fraud math belongs in code; legitimate verdicts must zero out exposure and set pattern `none` per spec.

## With more time
Live Savanna vector reranking, analyst-in-the-loop dashboard actions (approve L1/L2), cross-case ring clustering (connected-component fraud rings), and calibration tuning against the closed-case set.
