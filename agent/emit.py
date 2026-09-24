"""Emit + validate README answer files. Validator enforces every graded invariant so
bad outputs fail loudly here instead of scoring zero with the judges."""
PATTERNS = {"card_testing","card_not_present_fraud","card_not_present_new_device","out_of_region_use","account_takeover","undocumented","none"}
ACTIONS = {"ALLOW_TRANSACTION","DECLINE_TRANSACTION","MONITOR_CARD","MONITOR_CONNECTED_CARDS","WARN_CUSTOMER","VERIFY_WITH_CUSTOMER","STEP_UP_AUTH","BLOCK_CARD","BLOCK_ALL_CARDS","GENERATE_REPORT","CREATE_CASE","FILE_REPORT","ESCALATE_TO_ANALYST","CLOSE_NO_FRAUD"}
ROUTES = {"auto","L1","L2"}
STATUSES = {"open","closed_fraud","closed_legitimate","escalated"}
VERDICTS = {"fraud","legitimate","uncertain"}

def validate(a: dict, txn_lookup: dict | None = None) -> list:
    errs = []
    c = a["case"]
    if c["pattern"] not in PATTERNS: errs.append("bad pattern")
    if c["verdict"] not in VERDICTS: errs.append("bad verdict")
    if c["status"] not in STATUSES: errs.append("bad status")
    if c["pattern"] == "undocumented" and not c["pattern_description"]: errs.append("undoc needs description")
    if c["pattern"] != "undocumented" and c["pattern_description"]: errs.append("pattern_description must be empty unless undocumented")
    if not (0 <= c["fraud_probability"] <= 1): errs.append("prob range")
    # ---- memory-record extras (additive; must be well-formed when present) ----
    if "initial_probability" in c and not (0 <= c["initial_probability"] <= 1):
        errs.append("initial_prob range")
    for t in c.get("policy_trace", []):
        if t.get("policy") not in {f"R{i}" for i in range(1, 11)} | {"3a"}:
            errs.append(f"bad policy {t.get('policy')}"); break
        if not t.get("stages") or not set(t["stages"]) <= {"initial", "final"}:
            errs.append(f"policy {t.get('policy')} needs initial/final stages"); break
        if not t.get("actions"):
            errs.append(f"policy {t.get('policy')} needs citing actions"); break
    snap = c.get("graph_snapshot")
    if snap is not None:
        kinds = {"case", "card", "txn", "device", "prior"}
        ids = [n.get("id") for n in snap.get("nodes", [])]
        if len(ids) != len(set(ids)): errs.append("snapshot node ids must be unique")
        if len(ids) > 30: errs.append("snapshot too large (>30 nodes)")
        if len(snap.get("edges", [])) > 60: errs.append("snapshot too large (>60 edges)")
        for n in snap.get("nodes", []):
            if n.get("kind") not in kinds:
                errs.append(f"bad snapshot kind {n.get('kind')}"); break
        idset = set(ids)
        for e in snap.get("edges", []):
            if e.get("from") not in idset or e.get("to") not in idset:
                errs.append("snapshot edge endpoint missing"); break
        if str(snap.get("flagged_txn_id")) not in idset:
            errs.append("snapshot must contain the flagged txn")
    # verdict <-> pattern <-> status consistency
    if c["verdict"] == "legitimate":
        if c["affected_txn_ids"] or c["exposure_usd"] != 0: errs.append("legit must have empty affected/0 exposure")
        if c["pattern"] != "none": errs.append("legit must have pattern none")
        if c["status"] != "closed_legitimate": errs.append("legit must be closed_legitimate")
    if c["verdict"] == "fraud" and c["pattern"] == "none": errs.append("fraud must name a pattern")
    if c["verdict"] == "fraud" and c["status"] != "closed_fraud": errs.append("fraud must be closed_fraud")
    if c["verdict"] == "uncertain" and c["status"] not in ("escalated","open"): errs.append("uncertain must be escalated/open")
    if c["verdict"] != "legitimate" and c.get("flagged_txn_id") and str(c["flagged_txn_id"]) not in [str(x) for x in c["affected_txn_ids"]]:
        errs.append("flagged txn must be in affected_txn_ids")
    if not c["summary"] or not (2 <= len([s for s in c["summary"].split(". ") if s.strip()]) <= 6):
        errs.append("summary should be 2-6 sentences")
    if not c["written_to_graph"] or not c["graph_case_id"]: errs.append("case must be written to graph")
    for side in ("initial","final"):
        for act in a["next_best_actions"][side]:
            if act["action"] not in ACTIONS: errs.append(f"bad action {act['action']}")
            if act["route"] not in ROUTES: errs.append("bad route")
            if not act.get("reason"): errs.append(f"action {act['action']} needs a reason citing policy")
    if not a["next_best_actions"]["final"]: errs.append("final actions must not be empty")
    if not a["next_best_actions"]["what_changed"]: errs.append("what_changed required")
    has_file = any(x["action"]=="FILE_REPORT" for x in a["next_best_actions"]["final"])
    if a["sar"]["file"] != has_file: errs.append("sar.file must agree with FILE_REPORT in final")
    if a["sar"]["file"] and len(a["sar"]["narrative"].split()) < 40: errs.append("SAR narrative too short")
    if not a["sar"]["file"] and (a["sar"]["narrative"] or a["sar"]["subjects"] or a["sar"]["total_amount_usd"]):
        errs.append("no-report SAR must have empty narrative/subjects/amount")
    # cross-checks against the dataset (when a lookup is supplied)
    if txn_lookup is not None:
        for t in c["affected_txn_ids"]:
            if str(t) not in txn_lookup: errs.append(f"affected txn {t} not in dataset"); break
        if c["affected_txn_ids"]:
            exp = round(sum(abs(float(txn_lookup[str(t)].get("TransactionAmt") or 0)) for t in c["affected_txn_ids"] if str(t) in txn_lookup), 2)
            if abs(exp - c["exposure_usd"]) > 0.01: errs.append(f"exposure {c['exposure_usd']} != sum {exp}")
            if c["first_suspicious_txn_id"] not in [str(x) for x in c["affected_txn_ids"]]:
                errs.append("first_suspicious must be in affected_txn_ids")
        elif c["first_suspicious_txn_id"]:
            errs.append("empty affected must have empty first_suspicious")
        for e in c["evidence"]:
            for i in e.get("entity_ids", []):
                s = str(i)
                if s.isdigit() and s not in txn_lookup:
                    errs.append(f"evidence entity txn {s} not in dataset"); break
    return errs
