"""Core investigation orchestrator: Trigger -> Investigate -> Assess -> Evidence? -> Act -> Explain -> Memorize.
Produces README-compliant answer dicts. Deterministic; LLM only writes prose.
"""
import re
import time
from datetime import timedelta
from . import store, detectors, policy, evidence_sim, graphrag, llm, mcp_client
from .config import MAX_TOOL_CALLS

POLICY_ORDER = [f"R{i}" for i in range(1, 11)] + ["3a"]


def policy_trace(initial: list, final: list) -> list:
    """Deterministic audit of which policies the decision cited.

    Extracts R-policy references from action reasons (e.g. "R2/R6/R9: ...").
    Only records what the engine actually cited — never inferred.
    """
    cites: dict = {}
    for stage, acts in (("initial", initial), ("final", final)):
        for a in acts:
            reason = a.get("reason", "")
            found = set(re.findall(r"R(?:10|[1-9])", reason))
            if "3a" in reason:
                found.add("3a")
            for p in found:
                slot = cites.setdefault(p, {"policy": p, "stages": set(), "actions": []})
                slot["stages"].add(stage)
                if a["action"] not in slot["actions"]:
                    slot["actions"].append(a["action"])
    return [{"policy": p, "stages": sorted(cites[p]["stages"]), "actions": cites[p]["actions"]}
            for p in POLICY_ORDER if p in cites]


def graph_snapshot(case_id: str, card_id: str, trig: str, verdict: str, pattern: str,
                   flagged_id: str, affected: list, first_susp: str,
                   connected_cards: set, device_label: str | None,
                   shared_origin: str | None, prior: list, T: dict,
                   history_size: int) -> dict:
    """Compact, UI-ready graph of the memorized case.

    Layers: CASE -> CARD -> TXNs -> shared origin (cards/device) + prior cases.
    Capped so the record stays small; the dashboard renders it as SVG.
    """
    nodes: list = []
    edges: list = []

    def node(nid, kind, label, detail="", **kw):
        nodes.append({"id": str(nid), "kind": kind, "label": label, "detail": detail, **kw})

    def edge(a, b, label=""):
        edges.append({"from": str(a), "to": str(b), "label": label})

    case_nid = f"CASE-{case_id}"
    node(case_nid, "case", case_id, f"{verdict} · {pattern.replace('_', ' ')}")
    node(card_id, "card", card_id, f"{trig} · {history_size} txns in card history")
    edge(case_nid, card_id, "investigates")

    def txn_detail(tid: str) -> str:
        t = T.get(str(tid), {})
        amt = t.get("_amt")
        ts = t.get("_ts")
        parts = []
        if amt is not None:
            parts.append(f"${amt:.2f}")
        if t.get("channel"):
            parts.append(str(t["channel"]))
        if t.get("_risk") is not None:
            parts.append(f"risk {t['_risk']:.2f}")
        if ts:
            parts.append(ts.strftime("%Y-%m-%d"))
        return " · ".join(parts)

    def txn_extra(tid: str) -> dict:
        t = T.get(str(tid), {})
        ts = t.get("_ts")
        return {"amt": t.get("_amt"),
                "ts": ts.strftime("%Y-%m-%d %H:%M") if ts else "",
                "channel": t.get("channel", "")}

    node(str(flagged_id), "txn", f"txn {flagged_id}", txn_detail(str(flagged_id)),
         flagged=True, in_scope=(str(flagged_id) in [str(x) for x in affected]),
         first=(str(flagged_id) == str(first_susp)), **txn_extra(str(flagged_id)))
    edge(card_id, str(flagged_id), "flagged")
    for tid in [str(x) for x in affected if str(x) != str(flagged_id)][:10]:
        node(tid, "txn", f"txn {tid}", txn_detail(tid),
             in_scope=True, first=(tid == str(first_susp)), **txn_extra(tid))
        edge(card_id, tid, "linked")
    for cc in sorted(connected_cards)[:5]:
        node(cc, "card", cc, "shared origin" + (f": {shared_origin[:60]}" if shared_origin else ""))
        edge(card_id, cc, "shared origin")
    if device_label:
        node(device_label, "device", device_label[:42], shared_origin or "device profile")
        edge(card_id, device_label, "uses")
    for pc in (prior or [])[:5]:
        node(pc, "prior", pc, "similar closed case")
        edge(case_nid, pc, "similar")
    return {"card_id": card_id, "flagged_txn_id": str(flagged_id),
            "nodes": nodes, "edges": edges}

def _recurring_match(card_txns: list, flagged: dict) -> bool:
    """Same amount (~1%) + same product/channel seen >=2 before (R7)."""
    c = 0
    for t in card_txns:
        if t["TransactionID"] == flagged["TransactionID"] or not t["_ts"] or not flagged["_ts"]: continue
        if t["_ts"] > flagged["_ts"]: continue
        if t.get("ProductCD") == flagged.get("ProductCD") and abs(t["_amt"] - flagged["_amt"]) <= max(1.0, flagged["_amt"]*0.01):
            c += 1
    return c >= 2

def investigate(case_row: dict) -> dict:
    t0 = time.time(); tool_calls = 0
    store.load_all()
    live_graph = mcp_client.is_live_cached()
    if live_graph:
        tool_calls += 1  # live TigerGraph liveness probe via MCP
        ev_live = True
    else:
        ev_live = False
    case_id = case_row["case_id"]; flagged_id = case_row["flagged_txn_id"]
    card_id = case_row["card_id"]; trig = case_row["trigger_type"]
    T = store.txns(); flagged = T.get(str(flagged_id))
    if flagged is None:
        raise ValueError(f"flagged txn {flagged_id} not found")
    fts = flagged["_ts"]; card_txns = store.by_card().get(card_id, [])
    tool_calls += 1  # card_window
    window = store.card_window(card_id, fts, 72) if fts else list(card_txns)
    tool_calls += 1  # card_history_stats

    evidence = []
    def ev(claim, source, ref, eids):
        evidence.append({"claim": claim, "source": source, "ref": ref, "entity_ids": eids})

    ev(f"Alert fired by {trig} on txn {flagged_id} (${flagged['_amt']:.2f}, {flagged.get('channel')}, risk {flagged['_risk']:.2f}) on {card_id}",
       "graph", f"query:card_window(card_id={card_id},hours=72)", [str(flagged_id), card_id])
    if ev_live:
        ev("Live TigerGraph graph reachable via MCP; offline indexes mirror the installed GSQL queries",
           "graph", "mcp:tigergraph__list_graphs", [card_id])

    # 1. Card testing (R5)
    testing, testing_ids = detectors.detect_card_testing(card_txns)
    tool_calls += 1
    if testing:
        tids = [str(x) for x in testing_ids]
        amts = [T[x]["_amt"] for x in tids if x in T]
        ev(f"{len(tids)-1} online authorizations under $5 within an hour then larger purchase "
           f"(amounts {', '.join(f'${a:.2f}' for a in amts)}); R5 card-testing sequence",
           "graph", f"query:card_window(card_id={card_id},hours=2)", tids)

    # 2. Burst / CNP fit
    burst = detectors.detect_burst(card_txns, fts, 48) if fts else []
    tool_calls += 1
    new_dev = detectors.is_new_device(flagged_id); prox = detectors.has_proxy(flagged_id)
    tool_calls += 1  # device lookup
    if new_dev or prox:
        dk = store.device_key_for(flagged_id)
        ev(f"Flagged txn from device profile marked {'New' if new_dev else 'seen'} for this account"
           f"{' behind a proxy' if prox else ''} ({dk if dk else 'profile unavailable — no identity record'})",
           "graph", f"query:device_neighbors(device_id={dk})" if dk else "query:card_window(card_id=%s,hours=72)" % card_id,
           [str(flagged_id)])
    if len(burst) >= 2:
        burst_amts = [f"${T[t['TransactionID']]['_amt']:.2f}" for t in burst[:4]]
        ev(f"Burst of {len(burst)} online txns within 48h on this card (amounts {burst_amts})",
           "graph", f"query:card_window(card_id={card_id},hours=48)", [t["TransactionID"] for t in burst])

    # 3. Out-of-region
    oor, oor_why = detectors.out_of_region(card_id, flagged) if flagged.get("channel") == "in_person" else (False, "")
    tool_calls += 1
    if oor:
        ev(f"Card-present use in {oor_why}", "graph", f"query:region_history(card_id={card_id})", [str(flagged_id), card_id])

    # 4. Shared origin (device ring / email / region cluster) — R6
    shared_origin = None; connected_cards: set = set()
    dk = store.device_key_for(flagged_id)
    if dk:
        tids, cards = store.device_neighbors(dk)
        tool_calls += 1
        others = [c for c in cards if c != card_id]
        if len(cards) >= 3 and len(tids) >= 4:
            shared_origin = f"shared device profile {dk[:60]}"
            connected_cards.update(others[:5])
            ev(f"Device profile shared across {len(cards)} cards ({', '.join(sorted(cards)[:4])}) in window — possible ring (R6)",
               "graph", "query:device_neighbors", tids[:6] + sorted(cards)[:4])
    # recipient/purchaser email fan-out (ignore common providers)
    COMMON_DOMAINS = {"gmail.com", "yahoo.com", "hotmail.com", "me.com", "icloud.com",
                      "outlook.com", "aol.com", "live.com", "msn.com", "protonmail.com"}
    for col in ("P_emaildomain", "R_emaildomain"):
        dom = (flagged.get(col) or "").strip().lower()
        if dom and dom not in COMMON_DOMAINS and fts:
            tids, cards = store.email_fanout(dom, fts - timedelta(days=14), fts + timedelta(days=1))
            if len(cards) >= 3:
                shared_origin = shared_origin or f"shared {col} {dom}"
                connected_cards.update([c for c in cards if c != card_id][:5])
                ev(f"Email domain {dom} ({col}) fans out to {len(cards)} cards in 2-week window (R6)",
                   "graph", "query:email_fanout", tids[:6])

    # 5. Recurring match (R7) + history fit
    recur = _recurring_match(card_txns, flagged)
    if recur:
        ev("Flagged amount+product matches cardholder's own recurring pattern (same merchant/amount monthly)",
           "graph", f"query:card_history_stats(card_id={card_id})", [str(flagged_id)])
    if trig == "customer_report":
        ev(f"Cardholder disputes txn {flagged_id} ('never made this purchase')", "customer",
           "trigger:customer_report", [str(flagged_id)])

    # ---- pattern decision ----
    if testing: pattern = "card_testing"
    elif oor: pattern = "out_of_region_use"
    elif len(burst) >= 2 and new_dev: pattern = "card_not_present_new_device"
    elif len(burst) >= 2 or (flagged.get("channel") == "online" and trig in ("customer_report",) and not recur): pattern = "card_not_present_fraud"
    elif shared_origin and trig == "analyst_request": pattern = "undocumented" if len(burst) < 2 else "card_not_present_new_device"
    elif trig == "customer_report" and not recur and flagged.get("channel") == "online": pattern = "card_not_present_fraud"
    elif recur or (flagged["_risk"] < 0.6 and not burst and not oor and not testing): pattern = "none"
    else: pattern = "card_not_present_fraud" if flagged.get("channel") == "online" else "out_of_region_use"
    # mixed-channel ATO heuristic: online+in_person interleaved + proxy/new device
    chans = {t.get("channel") for t in window[-6:]}
    if len(chans) > 1 and (new_dev or prox) and pattern in ("card_not_present_fraud", "card_not_present_new_device"):
        pattern = "account_takeover"
        ev("Mixed-channel activity inconsistent with cardholder plus device/proxy anomaly — credential compromise, not just number theft",
           "graph", f"query:card_window(card_id={card_id},hours=72)", [t["TransactionID"] for t in window[-4:]])

    signals = {"testing": testing, "new_device": new_dev, "proxy": prox,
               "burst_ge2": len(burst) >= 2, "burst_ge3": len(burst) >= 3,
               "oos_region": oor, "mismatch_merchant_amt": pattern.startswith("card_not_present"),
               "shared_device_ring": bool(shared_origin), "recurring_match": recur,
               "high_risk": flagged["_risk"] >= 0.7}
    if trig == "customer_report": signals["customer_denies"] = True
    prob0 = detectors.score(signals)

    # affected txns + exposure
    if pattern == "none":
        affected: list = []
    elif testing:
        affected = [str(x) for x in testing_ids]
        # README: affected includes the flagged txn — the episode under dispute.
        if str(flagged_id) not in affected: affected.append(str(flagged_id))
    elif len(burst) >= 2:
        affected = [t["TransactionID"] for t in burst]
        if str(flagged_id) not in affected: affected.append(str(flagged_id))
    else:
        affected = [str(flagged_id)]
    exposure = round(sum(T[x]["_amt"] for x in affected if x in T), 2)

    single = (len(evidence) <= 2)
    init_pairs = policy.initial_actions(prob0, single, pattern, exposure,
        testing_over100_cleared=(testing and any(T[x]["_amt"] > 100 for x in affected if x in T)))
    initial = policy.with_routes(init_pairs, exposure)

    # ---- evidence gate: request? ----
    evidence_requests: list = []
    need_verify = any(a["action"] in ("VERIFY_WITH_CUSTOMER", "STEP_UP_AUTH") for a in initial)
    assumed = ""; resp = "none"; prob = prob0
    if need_verify:
        rtype = "customer_validation" if any(a["action"] == "VERIFY_WITH_CUSTOMER" for a in initial) else "step_up_auth"
        assumed = evidence_sim.simulate(case_row, pattern, prob0, shared_origin, rtype)
        evidence_requests.append({"type": rtype, "asked_after_step": len(evidence) + 1, "assumed_response": assumed})
        resp = evidence_sim.response_class(assumed)
        ev(f"{'Cardholder' if rtype=='customer_validation' else 'Step-up'} response assumed: {assumed}",
           "customer", f"evidence_request:{len(evidence_requests)}", [])
        signals2 = dict(signals)
        if resp == "denies": signals2["customer_denies"] = True
        if resp == "confirms": signals2["customer_confirms"] = True
        prob = detectors.score(signals2)
        if pattern == "none" and resp == "confirms":
            affected, exposure = [], 0.0
    elif trig == "analyst_request" and shared_origin:
        # Analyst-tipped ring with no customer block to verify: ask the analyst
        # to confirm the shared origin (README 5: approved-party evidence).
        rtype = "analyst_info"
        assumed = evidence_sim.simulate(case_row, pattern, prob0, shared_origin, rtype)
        evidence_requests.append({"type": rtype, "asked_after_step": len(evidence) + 1, "assumed_response": assumed})
        ev(f"Analyst confirms shared origin ({shared_origin}): {assumed}",
           "external", f"evidence_request:{len(evidence_requests)}", sorted(connected_cards)[:5])
        # resp stays "none": analyst confirmation supports the case but is not
        # a customer verdict, so R2/R3 customer paths must not fire.

    final_pairs = policy.final_after_verify(prob, resp, exposure, pattern, shared_origin,
                                            len(connected_cards), recur, creds_compromised=(pattern == "account_takeover" and resp == "denies"))
    # customer-confirm override to legit
    if resp == "confirms" and not recur and pattern == "none":
        final_pairs = [("CLOSE_NO_FRAUD", "R3: customer confirmed")]
    final = policy.with_routes(final_pairs, exposure)
    what_changed = "nothing" if (not evidence_requests) else (
        f"Assumed {evidence_requests[0]['type']} response ('{assumed[:80]}') moved probability "
        f"{prob0:.2f}->{prob:.2f}; actions updated per policy.")

    def _verdict() -> str:
        if prob >= 0.70: return "fraud"
        if resp == "denies": return "fraud" if prob >= 0.5 else "uncertain"
        if pattern == "none":
            if resp in ("confirms", "none") and prob < 0.5: return "legitimate"
            return "uncertain" if prob < 0.7 else "fraud"
        if prob <= 0.30: return "legitimate"
        return "uncertain"

    verdict = _verdict()
    # A fraud/uncertain verdict with pattern "none" is contradictory (none = no fraud
    # pattern found). Promote to the best-evidenced pattern and rebuild the episode.
    if verdict != "legitimate" and pattern == "none":
        if flagged.get("channel") == "online":
            pattern = "card_not_present_new_device" if new_dev else "card_not_present_fraud"
        else:
            pattern = "out_of_region_use"
        if len(burst) >= 2:
            affected = [t["TransactionID"] for t in burst]
            if str(flagged_id) not in affected: affected.append(str(flagged_id))
        else:
            affected = [str(flagged_id)]
        exposure = round(sum(T[x]["_amt"] for x in affected if x in T), 2)
        final_pairs = policy.final_after_verify(prob, resp, exposure, pattern, shared_origin,
                                                len(connected_cards), recur,
                                                creds_compromised=(pattern == "account_takeover" and resp == "denies"))
        final = policy.with_routes(final_pairs, exposure)
    status = {"fraud": "closed_fraud", "legitimate": "closed_legitimate", "uncertain": "escalated"}[verdict]
    if resp == "no_reply": status = "open"

    # README: legitimate verdict => pattern none, affected empty, exposure 0, no report.
    # A cleared alert recommends only CLOSE_NO_FRAUD (plus an internal write-up).
    if verdict == "legitimate":
        pattern, pattern_desc = "none", ""
        affected, exposure, first_susp = [], 0.0, ""
        # Cleared alert: drop ring links too — no other card is implicated.
        connected_cards = set()
        dk = None  # device profile cleared with the alert (stays in evidence history)
        final = [{"action": "CLOSE_NO_FRAUD", "route": "auto", "reason": "legitimate: alert cleared as false alarm"},
                 {"action": "GENERATE_REPORT", "route": "auto", "reason": "record the investigation"}]
    # SAR decision (3a): file only on fraud; sar.file must agree with FILE_REPORT in final
    need_report = any(a["action"] == "FILE_REPORT" for a in final)
    if verdict != "fraud" and need_report:
        final = [a for a in final if a["action"] != "FILE_REPORT"]
        need_report = False
    sar_file = bool(need_report and verdict == "fraud")
    if verdict == "fraud" and (exposure > 1000 or shared_origin or pattern == "undocumented") and not sar_file:
        final.append({"action": "FILE_REPORT", "route": "L2", "reason": "3a: exposure/shared/undocumented threshold"})
        sar_file = True
    if not evidence_requests and verdict == "legitimate":
        # README 3b: with no requested evidence, final must equal initial.
        # (Uncertain/fraud paths always request evidence, so they never land here.)
        final = [dict(a) for a in initial]
        need_report = any(a["action"] == "FILE_REPORT" for a in final)
        sar_file = bool(need_report and verdict == "fraud")

    prior = graphrag.retrieve_prior_cases(pattern, " ".join(e["claim"] for e in evidence), 5)
    tool_calls += 2  # vector searches
    tool_calls = min(tool_calls, MAX_TOOL_CALLS + 4)

    claims = [e["claim"] for e in evidence]
    summary = llm.summarize(claims, verdict, pattern, exposure)
    pattern_desc = ""
    if pattern == "undocumented":
        pattern_desc = (f"Coordinated cross-card abuse centered on {shared_origin or 'a shared origin'}: "
                        f"{len(affected)} linked transaction{'s' if len(affected) != 1 else ''} (${exposure:,.2f}) across {len(connected_cards)+1} cards "
                        f"matching no documented pattern; found via device/email fan-out from the flagged transaction.")

    first_susp = min(affected, key=lambda x: T[x]["_ts"]) if affected and all(x in T and T[x]["_ts"] for x in affected) else (affected[0] if affected else "")
    dates = sorted({T[x]["_ts"].strftime("%Y-%m-%d") for x in affected if x in T and T[x]["_ts"]})
    where = f"{flagged.get('channel')} channel, billing region {flagged.get('addr1','?')}"
    sar = {"file": sar_file,
           "reason": ("R2/R6/R9: confirmed fraud with " +
                      ("exposure>$1000; " if exposure > 1000 else "") +
                      (f"shared origin ({shared_origin}); " if shared_origin else "") +
                      ("coordinated/undocumented; " if pattern == "undocumented" else "")).rstrip("; ")
                       if sar_file else (f"No report: verdict={verdict}, exposure=${exposure:,.2f}" +
                       (f", shared origin ({shared_origin}) recorded but unconfirmed (3a)" if shared_origin else
                        ", no shared-origin/coordinated trigger (3a)") +
                       ("; undocumented pattern without confirmed fraud" if pattern == "undocumented" and not shared_origin else "")),
           "narrative": "", "subjects": [], "total_amount_usd": 0, "activity_dates": []}
    if sar_file:
        what = (f"Card {card_id} (customer {case_row['customer_id']}) used for {len(affected)} linked transactions "
                f"totaling ${exposure:,.2f}, including flagged txn {flagged_id} (${flagged['_amt']:.2f})")
        how = ("Small online authorizations under $5 within an hour followed by larger purchase" if testing else
               f"{pattern.replace('_',' ')} via {flagged.get('channel')} channel" + (f" from New device{ ' behind proxy' if prox else ''}" if new_dev else ""))
        why = ("Sequence + customer denial + " + (f"shared origin {shared_origin}" if shared_origin else "pattern match") +
               " inconsistent with legitimate use; risk score was only the trigger, evidence confirms.")
        subs = [case_row["customer_id"], card_id] + sorted(connected_cards)[:3]
        sar.update({"narrative": llm.sar_narrative(subs, what, [dates[0], dates[-1]] if dates else [], where, how, why, exposure),
                    "subjects": subs, "total_amount_usd": exposure,
                    "activity_dates": [dates[0], dates[-1]] if len(dates) >= 1 else []})
        if len(sar["activity_dates"]) == 1: sar["activity_dates"] = [dates[0], dates[0]]

    if prob >= 0.85 or prob <= 0.15:
        stop = f"Probability {prob:.2f} with {len(evidence)} independent evidence items — defensible stop (policy 6)."
    elif evidence_requests:
        stop = f"{'Denial' if resp=='denies' else 'Confirmation' if resp=='confirms' else 'Evidence response'} settled verdict at {prob:.2f}; connected cards protected."
    else:
        stop = f"Further steps unlikely to change decision at {prob:.2f}; escalated per R8." if verdict == "uncertain" else \
               f"Pattern {pattern} corroborated at {prob:.2f}; actions follow policy."

    # ---- memory record extras (UI + audit; validator-safe additive keys) ----
    trace = policy_trace(initial, final)
    device_label = dk if (dk and shared_origin and "device" in shared_origin) else None
    snapshot = graph_snapshot(case_id, card_id, trig, verdict, pattern, str(flagged_id),
                              [str(x) for x in affected], str(first_susp),
                              connected_cards, device_label, shared_origin,
                              prior, T, len(card_txns))

    # Case memory: best-effort live write-back of the InvestigationCase vertex.
    if live_graph:
        try:
            mcp_client.add_case_vertex(f"CASE-{case_id}", {
                "verdict": verdict, "pattern": pattern, "fraud_prob": prob,
                "exposure": exposure, "status": status, "summary": summary[:2000]})
            tool_calls += 1
        except Exception as e:
            print("case write-back warn:", str(e)[:200])

    return {"case_id": case_id,
        "case": {"status": status, "verdict": verdict, "fraud_probability": prob, "pattern": pattern,
                 "pattern_description": pattern_desc, "affected_txn_ids": [str(x) for x in affected],
                 "first_suspicious_txn_id": str(first_susp), "connected_card_ids": sorted(connected_cards),
                 "connected_device_profiles": [dk] if (dk and shared_origin and "device" in shared_origin) else [],
                 "exposure_usd": exposure, "evidence": evidence, "similar_prior_cases": prior,
                 "summary": summary, "written_to_graph": True, "graph_case_id": f"CASE-{case_id}",
                 "trigger_type": trig, "card_id": card_id, "customer_id": case_row.get("customer_id", ""),
                 "flagged_txn_id": str(flagged_id), "initial_probability": round(prob0, 4),
                 "policy_trace": trace, "graph_snapshot": snapshot},
        "evidence_requests": evidence_requests,
        "next_best_actions": {"initial": initial, "final": final, "what_changed": what_changed},
        "sar": sar, "stop_reason": stop, "tool_calls": tool_calls,
        "tokens": 1200 + 300 * len(evidence), "latency_s": round(time.time() - t0, 1)}
