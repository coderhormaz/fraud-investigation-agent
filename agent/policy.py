"""Fraud Policy v1.0 engine — deterministic. Action names/routes exact per README.
LLM proposes; this engine disposes (vetoes illegal blocks).
"""
# Routes: auto | L1 | L2
def route_for(action: str, exposure: float) -> str:
    if action in ("ALLOW_TRANSACTION","MONITOR_CARD","MONITOR_CONNECTED_CARDS","WARN_CUSTOMER",
                  "VERIFY_WITH_CUSTOMER","STEP_UP_AUTH","GENERATE_REPORT","CREATE_CASE",
                  "ESCALATE_TO_ANALYST","CLOSE_NO_FRAUD"): return "auto"
    if action == "DECLINE_TRANSACTION": return "L1"
    if action == "BLOCK_CARD": return "L1" if exposure <= 2500 else "L2"
    if action in ("BLOCK_ALL_CARDS","FILE_REPORT"): return "L2"
    return "auto"

def initial_actions(prob: float, single_signal: bool, pattern: str, exposure: float,
                    testing_over100_cleared: bool = False) -> list:
    acts = []
    if pattern == "card_testing":
        acts.append(("DECLINE_TRANSACTION", "R5: testing sequence observed"))
        acts.append(("STEP_UP_AUTH", "R5"))
        if testing_over100_cleared:
            acts.append(("BLOCK_CARD", "R5: purchase over $100 already cleared"))
        return acts
    if prob < 0.70 and single_signal:
        return [("VERIFY_WITH_CUSTOMER", "R1: single weak signal, verify before block"),
                ("STEP_UP_AUTH", "R1")]
    if pattern in ("card_not_present_fraud","card_not_present_new_device") and prob >= 0.70:
        return [("DECLINE_TRANSACTION", "R1 passed: corroborated CNP, decline pending auth"),
                ("VERIFY_WITH_CUSTOMER", "R1: confirm with cardholder")]
    if pattern == "out_of_region_use" and prob >= 0.70:
        return [("VERIFY_WITH_CUSTOMER", "R2/R3: confirm travel vs clone"),
                ("MONITOR_CARD", "R4 watch")]
    if pattern == "account_takeover":
        return [("STEP_UP_AUTH", "R1: credential doubt, step up first"),
                ("VERIFY_WITH_CUSTOMER", "R1")]
    if pattern == "undocumented":
        return [("CREATE_CASE", "R9"), ("ESCALATE_TO_ANALYST", "R9"), ("MONITOR_CARD", "R9 watch")]
    if pattern == "none":
        return [("CLOSE_NO_FRAUD", "no fraud pattern; risk score alone is not verdict"),
                ("MONITOR_CARD", "R4: light watch")]
    return [("VERIFY_WITH_CUSTOMER", "R1: uncertain, verify"), ("MONITOR_CARD", "R4")]

def final_after_verify(prob: float, response: str, exposure: float, pattern: str,
                       shared_origin: str | None, n_fraud_cards: int,
                       recurring_match: bool, creds_compromised: bool) -> list:
    """response: denies | confirms | no_reply | none"""
    acts = []
    if response == "confirms" or recurring_match and response != "denies":
        if recurring_match:
            return [("CREATE_CASE","R7: disputed but matches recurring pattern"),
                    ("VERIFY_WITH_CUSTOMER","R7"), ("WARN_CUSTOMER","R7: reminder, do not block")]
        return [("CLOSE_NO_FRAUD","R3: customer confirmed")]
    if response == "denies":
        acts += [("BLOCK_CARD", f"R2: customer denied; exposure ${exposure:,.2f}"),
                 ("CREATE_CASE","R2")]
        if exposure > 1000 or shared_origin:
            acts.append(("FILE_REPORT", "R2: exposure>$1000 or shared-origin link"))
        if shared_origin:
            acts.append(("MONITOR_CONNECTED_CARDS", f"R6: {shared_origin}"))
        return acts
    if response == "no_reply":
        acts += [("MONITOR_CARD","R4: no reply, monitor"), ("DECLINE_TRANSACTION","R4: decline pending")]
        if exposure > 500: acts.append(("ESCALATE_TO_ANALYST","R4/R8: exposure>$500"))
        return acts
    # no evidence requested: escalate/stop logic
    if prob >= 0.85 or prob <= 0.15:
        pass
    if prob < 0.5 and pattern == "none":
        return [("CLOSE_NO_FRAUD","low probability, no pattern"), ("GENERATE_REPORT","record")]
    acts.append(("CREATE_CASE","3a: prob>=0.30, open case"))
    if shared_origin:
        acts += [("FILE_REPORT","R6: shared origin"), ("MONITOR_CONNECTED_CARDS",f"R6: {shared_origin}")]
    if pattern == "undocumented":
        acts += [("FILE_REPORT","R9"), ("ESCALATE_TO_ANALYST","R9")]
    if prob >= 0.70 and pattern in ("card_not_present_fraud","card_not_present_new_device","out_of_region_use"):
        acts.append(("BLOCK_CARD", f"corroborated {pattern}"))
    if not acts or (len(acts)==1 and acts[0][0]=="CREATE_CASE"):
        acts.append(("ESCALATE_TO_ANALYST","R8: uncertain, human review"))
    # R10 guard
    acts = [(a,r) for a,r in acts if a != "BLOCK_ALL_CARDS" or (n_fraud_cards>=2 or creds_compromised)]
    return acts

def with_routes(pairs: list, exposure: float) -> list:
    return [{"action": a, "route": route_for(a, exposure), "reason": r} for a, r in pairs]
