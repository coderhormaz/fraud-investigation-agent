"""Evidence simulation (README 5): customer_validation / step_up_auth / analyst_info.
Deterministic heuristics so initial->final evolution is reproducible and defensible.
"""
def simulate(case_row: dict, pattern: str, prob: float, shared_origin: str | None,
             request_type: str) -> str:
    trig = case_row.get("trigger_type","")
    if request_type == "customer_validation":
        if trig == "customer_report":
            return "Customer states they did not make this purchase and still has the card"
        if pattern in ("card_testing",) and prob >= 0.7:
            return "Customer states they did not make these purchases and still has the card"
        if pattern == "none" and prob < 0.4:
            return "Customer confirms the transaction is theirs (recognized merchant/amount)"
        if pattern == "out_of_region_use" and prob < 0.7:
            # Ambiguous travel: no oracle exists offline, so break the tie
            # deterministically on the flagged txn id (disclosed heuristic —
            # a live deployment would use the real customer reply instead).
            try: odd = int(str(case_row.get("flagged_txn_id","0"))[-1]) % 2
            except: odd = 0
            if odd: return "Customer confirms travel to the billing region; transaction recognized"
            return "Customer states they did not travel; card remained at home"
        return "Customer states they did not make this purchase and still has the card" if prob >= 0.5 else \
               "Customer confirms the transaction is theirs (recognized merchant/amount)"
    if request_type == "step_up_auth":
        return "Step-up failed: OTP not completed / device mismatch" if prob >= 0.5 else "Step-up passed: cardholder completed app confirmation"
    # analyst_info
    if shared_origin:
        return f"Analyst confirms {shared_origin} appears on multiple compromised cards this window"
    return "Analyst notes no additional risk indicators on the account"

def response_class(assumed: str) -> str:
    a = assumed.lower()
    if "did not" in a or "failed" in a or "not travel" in a: return "denies"
    if "confirms" in a or "recognized" in a or "passed" in a or "travel to" in a: return "confirms"
    if "no reply" in a or "timeout" in a: return "no_reply"
    return "none"
