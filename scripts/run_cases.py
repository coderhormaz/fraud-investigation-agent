"""Run agent on case pack -> cases/*.json
Usage: python scripts/run_cases.py [--cases HHG-001,HHG-002] [--limit 3] [--validate-only]
Exit code is non-zero if any file fails validation.
"""
import argparse, json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from agent import store, orchestrator, emit
from agent.config import CASES_OUT_DIR

def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cases", default="")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--validate-only", action="store_true",
                    help="skip investigation; just validate existing cases/*.json")
    args = ap.parse_args()
    CASES_OUT_DIR.mkdir(parents=True, exist_ok=True)
    if args.validate_only:
        failed = 0
        for p in sorted(CASES_OUT_DIR.glob("HHG-*.json")):
            try:
                ans = json.loads(p.read_text(encoding="utf-8"))
            except (OSError, ValueError) as e:
                print(f"  {p.name}: UNREADABLE {e}"); failed += 1; continue
            errs = emit.validate(ans, store.txns())
            print(f"  {p.name}: {'OK' if not errs else errs}")
            failed += bool(errs)
        print(f"Validated ({1 if failed else 0} failures)")
        return 1 if failed else 0
    pack = store.pack()
    if args.cases:
        want = set(args.cases.split(","))
        pack = [c for c in pack if c["case_id"] in want]
    if args.limit: pack = pack[:args.limit]
    rows, failed = [], 0
    for row in pack:
        print(f"== {row['case_id']} ({row['trigger_type']}) flagged={row['flagged_txn_id']} ==")
        try:
            ans = orchestrator.investigate(row)
        except Exception as e:
            print(f"  ERROR: {e}"); failed += 1; continue
        errs = emit.validate(ans, store.txns())
        if errs: print("  VALIDATION:", errs); failed += 1
        else:
            c0 = ans["case"]
            snap = c0.get("graph_snapshot", {})
            print(f"  {c0['verdict']} {c0['pattern']} p={c0.get('initial_probability')}"
                  f"->{c0['fraud_probability']} exp=${c0['exposure_usd']} "
                  f"policies={[t['policy'] for t in c0.get('policy_trace', [])]} "
                  f"graph={len(snap.get('nodes', []))}n/{len(snap.get('edges', []))}e")
        (CASES_OUT_DIR / f"{row['case_id']}.json").write_text(json.dumps(ans, indent=2), encoding="utf-8")
        c = ans["case"]
        rows.append((row["case_id"], c["verdict"], c["pattern"], c["fraud_probability"], c["exposure_usd"]))
    print(f"\n{'case':<10}{'verdict':<12}{'pattern':<28}{'prob':<7}exposure")
    for r in rows:
        print(f"{r[0]:<10}{r[1]:<12}{r[2]:<28}{r[3]:<7}{r[4]}")
    print(f"Wrote {len(rows)} files to {CASES_OUT_DIR} ({failed} failures)")
    return 1 if failed else 0

if __name__ == "__main__":
    sys.exit(main())
