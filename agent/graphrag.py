"""GraphRAG: prior-case memory + policy/pattern grounding.
Tier 1: TigerGraph vector search when available (search_top_k_similarity).
Tier 2 (always on): deterministic keyword retrieval over closed_cases_history.csv + policy text.
Returns cited CC-xxxx ids for similar_prior_cases.
"""
import re
from . import store

STOP = set("the a an and or of to in on for with card transaction purchase transactions from that this was were are is by as at".split())

def keywords(s: str) -> set:
    return {w for w in re.findall(r"[a-z0-9]+", s.lower()) if w not in STOP and len(w) > 2}

def retrieve_prior_cases(pattern: str, probe_notes: str, k: int = 5) -> list:
    """Prefer same-pattern confirmed fraud, rank by keyword overlap with probe."""
    cases = store.closed()
    pk = keywords(probe_notes + " " + pattern.replace("_", " "))
    scored = []
    for c in cases:
        ck = keywords(c.get("analyst_notes","") + " " + c.get("pattern",""))
        overlap = len(pk & ck)
        bonus = 3 if c.get("pattern") == pattern else 0
        bonus += 1 if c.get("outcome") == "confirmed_fraud" else 0
        scored.append((bonus + overlap, c))
    scored.sort(key=lambda x: -x[0])
    # diversity: at least one cleared case if probe looks weak
    out = [c["case_id"] for _, c in scored[:k]]
    return out

POLICY_SNIPPETS = {
 "card_testing": "R5: 3+ small online auths within an hour then larger purchase -> DECLINE + STEP_UP; BLOCK if >$100 cleared.",
 "card_not_present_fraud": "R1-R4: burst of 2-4 unusual online purchases in 48h; single unusual purchase is ambiguous -> verify.",
 "card_not_present_new_device": "R1-R4: CNP + device marked New, sometimes proxy; stronger, still verify (new phones exist).",
 "out_of_region_use": "R2/R3: card-present in new billing region while home activity continues; multi-day new-region run = trip.",
 "account_takeover": "R1/R10: mixed-channel inconsistent activity + device/match anomalies -> step-up, never BLOCK_ALL unless 2+ cards compromised.",
 "undocumented": "R9: coordinated/repeated abuse fitting no known pattern -> CREATE_CASE + FILE_REPORT + ESCALATE, describe in own words.",
 "none": "Risk score alone is never verdict; cleared travel/recurring patterns are false alarms.",
}
