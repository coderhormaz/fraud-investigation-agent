"""Deterministic fraud-pattern detectors + calibrated scorer.
LLM never decides fraud math; these functions do. Mirrors GSQL logic.
"""
from datetime import timedelta
from . import store

def detect_card_testing(card_txns: list) -> tuple[bool, list]:
    """R5: >=3 small (<$5) online auths within 1h, then larger purchase."""
    small = [t for t in card_txns if t["_amt"] < 5 and t.get("channel") == "online" and t["_ts"]]
    small.sort(key=lambda x: x["_ts"])
    for i in range(len(small)):
        grp = [small[i]]
        for t in small[i+1:]:
            if (t["_ts"] - grp[0]["_ts"]) <= timedelta(hours=1): grp.append(t)
            else: break
        if len(grp) >= 3:
            end = grp[-1]["_ts"]
            follow = [t for t in card_txns if t["_ts"] and end < t["_ts"] <= end + timedelta(hours=48) and t["_amt"] >= 5]
            if follow:
                eps = grp + [min(follow, key=lambda x: x["_ts"])]
                return True, [t["TransactionID"] for t in eps]
    return False, []

def detect_burst(card_txns: list, anchor, hours: int = 48) -> list:
    lo = anchor.timestamp() - hours*3600; hi = anchor.timestamp() + hours*3600
    w = [t for t in card_txns if t["_ts"] and lo <= t["_ts"].timestamp() <= hi and t.get("channel") == "online"]
    return sorted(w, key=lambda x: x["_ts"])

def is_new_device(txn_id: str) -> bool:
    r = store.ident().get(str(txn_id), {})
    return (r.get("id_15") or "").strip().lower() == "new"

def has_proxy(txn_id: str) -> bool:
    r = store.ident().get(str(txn_id), {})
    v = (r.get("id_23") or "").strip().lower()
    return v in ("transparent", "anonymous", "hidden")

def out_of_region(card_id: str, txn: dict) -> tuple[bool, str]:
    hist = store.region_counts(card_id)
    region = txn.get("addr1", "") or "NA"
    if not hist: return False, ""
    home = max(hist, key=hist.get)
    if region != home and hist.get(region, 0) <= 2 and sum(hist.values()) >= 5:
        return True, f"region {region} unseen (home {home}, {sum(hist.values())} prior txns)"
    return False, ""

def score(prob_signals: dict) -> float:
    """Calibrated combiner. Signals: testing, new_device+proxy, burst_fit, oos_region,
    customer_denies (+0.35), customer_confirms (-0.6), history_fit (-), high_risk(+0.05)."""
    p = 0.15
    if prob_signals.get("testing"): p += 0.55
    if prob_signals.get("new_device"): p += 0.18
    if prob_signals.get("proxy"): p += 0.10
    if prob_signals.get("burst_ge2"): p += 0.15
    if prob_signals.get("burst_ge3"): p += 0.10
    if prob_signals.get("oos_region"): p += 0.20
    if prob_signals.get("mismatch_merchant_amt"): p += 0.12
    if prob_signals.get("shared_device_ring"): p += 0.15
    if prob_signals.get("customer_denies"): p += 0.35
    if prob_signals.get("customer_confirms"): p -= 0.60
    if prob_signals.get("recurring_match"): p -= 0.25
    if prob_signals.get("high_risk"): p += 0.05
    return round(max(0.02, min(0.97, p)), 2)
