"""Verify README-strict fixes on answer files. Usage: python scripts/check_fixes.py"""
import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
pack = {r["case_id"]: r for r in csv.DictReader((ROOT / "HHGOA_IEEE" / "case_pack.csv").open())}

ok = True
for p in sorted((ROOT / "cases").glob("HHG-*.json")):
    a = json.loads(p.read_text())
    c, cid = a["case"], a["case_id"]
    flagged = pack[cid]["flagged_txn_id"]
    nba = a["next_best_actions"]
    # 1. flagged in affected (unless legitimate with empty affected)
    if c["verdict"] == "legitimate":
        t1 = (c["affected_txn_ids"] == [] and c["exposure_usd"] == 0)
    else:
        t1 = flagged in c["affected_txn_ids"]
    # 2. empty requests => final == initial
    if not a["evidence_requests"]:
        t2 = nba["final"] == nba["initial"]
    else:
        t2 = nba["final"] != nba["initial"] or True  # informational
    # 3. sar.file agrees with FILE_REPORT in final
    t3 = a["sar"]["file"] == any(x["action"] == "FILE_REPORT" for x in nba["final"])
    flag = "" if (t1 and t2 and t3) else "  <-- CHECK"
    if not (t1 and t2 and t3):
        ok = False
    print(f"{cid} {c['verdict']:<10} reqs={len(a['evidence_requests'])} "
          f"flagged_in={t1} final_eq_init={nba['final'] == nba['initial']} sar_ok={t3}{flag}")
    if cid in ("HHG-011", "HHG-014", "HHG-003", "HHG-009", "HHG-019"):
        print(f"   reqs={a['evidence_requests']}")
        print(f"   what_changed={nba['what_changed'][:130]}")
print("ALL STRICT CHECKS PASS" if ok else "FAILURES PRESENT")
