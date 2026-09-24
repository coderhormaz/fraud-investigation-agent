# Demo video script — 4 minutes, one take friendly

**Goal:** a judge understands the problem, sees the agent solve a hard case end
to end, sees it handle uncertainty and a false alarm, and believes the
TigerGraph story. Target **3:30–4:30**.

**Before recording:** run `python scripts/run_cases.py` (all 20 fresh),
`uvicorn server:app --port 8000` in one terminal, `streamlit run app.py` in
another. Open the dashboard, select HHG-006. Open `cases/HHG-006.json` in an
editor for one 5-second scroll. Resolution 1080p, dashboard at ~125% zoom.

---

## 0:00–0:30 — The problem (dashboard queue on screen)

> "Fraud analysts drown in alerts, and risk scores lie — most high-score alerts
> here turn out legitimate. We built an agent on TigerGraph that takes an alert
> to a defensible action: investigate the graph, assess uncertainty, gather
> evidence through policy-approved steps, then recommend — with who must approve."

Show: masthead + queue tab (20 cases, verdict mix: 10 fraud, 9 legitimate,
1 uncertain). Point at the p₀→p-final column: "every score must earn its move."

## 0:30–1:50 — The hard case: HHG-006 (account takeover, $1,906)

Open HHG-006. Verdict banner: FRAUD · account_takeover · 0.97.

> "A customer says: I never made this $482 purchase. The agent pulls the
> 72-hour card window — a burst — plus a new device behind a proxy and mixed
> channels. That's credential compromise, not just a stolen number."

Show: Graph tab (attack path case→card→flagged txns) → Evidence tab (8 items,
each with source + query ref).

> "Weak signal first, so policy R1 says verify before blocking. Watch the
> Decision tab: probability starts at 0.97 on the burst-plus-device evidence,
> and the denial confirms the block."

Show: Next-best action tab, initial vs final side by side. "Initial actions are
just step-up auth and a customer check — both auto-approved, no block on a
single signal. The customer denies. That settles it: finals become block card,
open a case, file a suspicious activity report, and monitor connected cards —
with L1/L2 routes stated." Then SAR tab:
"the report a regulator could actually read."

## 1:50–2:50 — Uncertainty done right: HHG-014 (the 0.05 that mattered)

Switch to HHG-014. Banner: UNCERTAIN · undocumented.

> "This is my favorite case. The model scored it 0.05 — nothing. But an analyst
> noticed one odd device. The agent fanned out across the graph: 23 cards share
> that device. No known pattern fits, so it doesn't force one — it calls it
> undocumented, asks the analyst to confirm the ring, and escalates instead of
> blocking. No report filed, because suspicion isn't confirmation. That
> restraint is the whole point."

Show: graph with the shared-device node, evidence list (device ring + analyst
confirmation), Decision tab p stuck at 0.48 → escalated per R8/R9.

## 2:50–3:20 — The false alarm: HHG-003 (30 seconds)

Switch to HHG-003. Banner: LEGITIMATE.

> "And it clears false alarms. A $49 dispute matching the customer's own
> recurring pattern gets closed with a light monitoring watch, never a block.
> Half this pack is legitimate — an agent that blocks everything scores badly,
> and ours doesn't."

## 3:20–4:00 — Memory + live graph + close

> "Every closed case is written back to TigerGraph as a case vertex — twenty of
> them live in Savanna right now — so the next investigation retrieves them as
> memory. Six GSQL queries do the traversals, MCP exposes them to the agent,
> and a deterministic policy engine — not the LLM — decides every action."

Show (quick cuts): terminal `is_live()` → True; one JSON scroll showing
`evidence_requests`, `next_best_actions.initial/final`, `written_to_graph`;
API `/health` in browser.

> "Uncertain signal in, defensible action out — with the full audit trail. That's
> the demo."

---

**Recording checklist:** ☐ dashboard loaded, no console errors ☐ mic check, no
notifications ☐ do HHG-006 → 014 → 003 in order, no backtracking ☐ keep cursor
still while talking ☐ end under 4:30 (cut the JSON scroll first if long).
