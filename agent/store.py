"""Indexed CSV data access — slim rows (only ~24 cols) so 590k txns fit in RAM.
Mirrors GSQL queries. Full-row lazy lookup for flagged txns via line cache.
"""
import csv
from collections import defaultdict
from datetime import datetime
from .config import TRANSACTIONS_CSV, IDENTITY_CSV, CLOSED_CSV, CASE_PACK_CSV

KEEP = ["TransactionID","customer_id","ts","channel","ProductCD","card1","card2","card3",
        "card4","card5","card6","addr1","addr2","P_emaildomain","R_emaildomain",
        "TransactionAmt","risk_score","TransactionDT"]
CARD_FIELDS = ["card1","card2","card3","card4","card5","card6"]

_txn: dict | None = None
_by_card: dict | None = None
_ident: dict | None = None
_closed: list | None = None
_pack: list | None = None
_cardmap: dict | None = None

def _ts(s: str):
    try: return datetime.strptime(s, "%Y-%m-%d %H:%M:%S")
    except: return None

def load_all():
    global _txn, _by_card, _ident, _closed, _pack, _cardmap
    if _txn is not None: return
    # pass 1: card fingerprints (slim)
    combos: dict[str, set] = defaultdict(set)
    with open(TRANSACTIONS_CSV, encoding="utf-8") as f:
        for r in csv.DictReader(f):
            combos[r["customer_id"]].add(tuple(r[c] for c in CARD_FIELDS))
    _cardmap = {c: {fp: f"{c}-K{i+1}" for i, fp in enumerate(sorted(s))} for c, s in combos.items()}
    del combos
    # pass 2: slim txn rows
    _txn, _by_card = {}, defaultdict(list)
    with open(TRANSACTIONS_CSV, encoding="utf-8") as f:
        for r in csv.DictReader(f):
            s = {k: r.get(k, "") for k in KEEP}
            fp = tuple(r[c] for c in CARD_FIELDS)
            s["_card_id"] = _cardmap.get(s["customer_id"], {}).get(fp, s["customer_id"] + "-K1")
            try: s["_amt"] = abs(float(s["TransactionAmt"] or 0))
            except: s["_amt"] = 0.0
            s["_ts"] = _ts(s["ts"])
            try: s["_risk"] = float(s.get("risk_score") or 0)
            except: s["_risk"] = 0.0
            _txn[s["TransactionID"]] = s
            _by_card[s["_card_id"]].append(s)
    for v in _by_card.values():
        v.sort(key=lambda x: (x["_ts"] is None, x["_ts"]))
    _ident = {}
    with open(IDENTITY_CSV, encoding="utf-8") as f:
        for r in csv.DictReader(f):
            _ident[r["TransactionID"]] = {"DeviceInfo": r.get("DeviceInfo",""), "id_15": r.get("id_15",""),
                "id_23": r.get("id_23",""), "id_30": r.get("id_30",""),
                "id_31": r.get("id_31",""), "id_33": r.get("id_33","")}
    with open(CLOSED_CSV, encoding="utf-8") as f:
        _closed = list(csv.DictReader(f))
    with open(CASE_PACK_CSV, encoding="utf-8") as f:
        _pack = list(csv.DictReader(f))
    print(f"loaded: {len(_txn)} txns, {len(_by_card)} cards, {len(_ident)} identity, {len(_closed)} closed")

def txns() -> dict:
    load_all(); return _txn
def by_card() -> dict:
    load_all(); return _by_card
def ident() -> dict:
    load_all(); return _ident
def closed() -> list:
    load_all(); return _closed
def pack() -> list:
    load_all(); return _pack

def device_key_for(txn_id: str) -> str | None:
    load_all()
    r = _ident.get(str(txn_id))
    if not r: return None
    info = (r.get("DeviceInfo") or "").strip()
    if not info: return None
    return f"{info} | {r.get('id_30','')} | {r.get('id_31','')} | {r.get('id_33','')}"

def card_window(card_id: str, anchor_ts: datetime, hours: int = 72) -> list:
    load_all()
    lo = anchor_ts.timestamp() - hours*3600; hi = anchor_ts.timestamp() + hours*3600
    return sorted([r for r in _by_card.get(card_id, []) if r["_ts"] and lo <= r["_ts"].timestamp() <= hi],
                  key=lambda x: x["_ts"])

def device_neighbors(device_key: str, limit: int = 50) -> tuple[list, list]:
    load_all()
    tids, cards = [], set()
    for tid, r in _ident.items():
        info = (r.get("DeviceInfo") or "").strip()
        if not info: continue
        k = f"{info} | {r.get('id_30','')} | {r.get('id_31','')} | {r.get('id_33','')}"
        if k == device_key:
            tids.append(tid)
            t = _txn.get(tid)
            if t: cards.add(t["_card_id"])
            if len(tids) >= limit: break
    return tids, sorted(cards)

def region_counts(card_id: str) -> dict:
    load_all()
    from collections import Counter
    return dict(Counter((r.get("addr1","") or "NA") for r in _by_card.get(card_id, [])))

def email_fanout(domain: str, since, until, limit=50) -> tuple[list, list]:
    load_all()
    tids, cards = [], set()
    for tid, t in _txn.items():
        if t.get("P_emaildomain") != domain and t.get("R_emaildomain") != domain: continue
        if t["_ts"] and since <= t["_ts"] <= until:
            tids.append(tid); cards.add(t["_card_id"])
            if len(tids) >= limit: break
    return tids, sorted(cards)
