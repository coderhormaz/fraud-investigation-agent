# Demo video script (3–5 min)

0:00–0:30 — The problem: analysts drown in alerts; risk scores lie. Show case_pack (20 alerts) + dashboard.
0:30–1:30 — HHG-006 (account takeover, $1,906): trigger → card window burst → New device + proxy → mixed channels → policy R1 verify → customer denies → BLOCK + CASE + FILE_REPORT. Show initial vs final actions.
1:30–2:30 — HHG-014 (analyst request): device ring across 23 cards → undocumented pattern, R9 escalate + monitor connected cards. Show graph memory tab.
2:30–3:30 — HHG-003 (legitimate): recurring-pattern match → R7 verify + warn, no block; contrast with HHG-010 ($1,000 CNP → block + report).
3:30–4:00 — Case memory: closed cases written back to TigerGraph, retrieved as similar_prior_cases. API + JSON outputs. Close: uncertain→defensible action with full audit trail.

Record: dashboard on screen, `python scripts/run_cases.py` run, one JSON file walkthrough, `uvicorn server:app` health check.
