"""Chunked loader to TigerGraph Savanna (uses store's card map — no rescan).
Loads the full schema: Customer/Card/Transaction/DeviceProfile/EmailDomain/
BillingRegion vertices + OWNS/MADE/FROM_DEVICE/PURCHASER_EMAIL/BILLED_IN edges.
Usage: python scripts/load_graph.py [--limit N] [--dry-run] [--chunksize 5000]
"""
import argparse, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from agent import store
from agent.config import *

def _connect():
    from pyTigerGraph import TigerGraphConnection
    conn = TigerGraphConnection(host=TG_HOST, graphname=TG_GRAPHNAME,
                                username=TG_USERNAME, password=TG_PASSWORD or None,
                                tgCloud=TG_TGCLOUD)
    if TG_API_TOKEN: conn.apiToken = TG_API_TOKEN
    print("TigerGraph:", conn.getVersion())
    return conn

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--offset", type=int, default=0)
    ap.add_argument("--skip-dims", action="store_true",
                    help="skip Customer/Card/Device/Email/Region upserts (already loaded)")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--chunksize", type=int, default=5000)
    args = ap.parse_args()
    store.load_all()
    T = store.txns()
    print(f"ready: {len(T)} txns indexed; card map covers {len(store._cardmap)} customers")
    if args.dry_run:
        print("dry-run: skipping TigerGraph upsert (set TG_* in .env to load live)")
        return
    try:
        conn = _connect()
    except Exception as e:
        print("Cannot reach TigerGraph — check .env:", str(e)[:300]); return
    items = list(T.values())
    if args.offset: items = items[args.offset:]
    if args.limit: items = items[:args.limit]
    print(f"slice: offset={args.offset} n={len(items)}", flush=True)
    B = args.chunksize
    customers, cards, devices, emails, regions = {}, {}, {}, {}, {}
    made, from_dev, purchaser, billed, owns = [], [], [], [], []
    for t in items:
        tid = t["TransactionID"]; cid = t["_card_id"]; cust = t["customer_id"]
        customers[cust] = {"customer_id": cust}
        cards[cid] = {"card_id": cid, "customer_id": cust}
        owns.append((cust, cid))
        made.append((cid, tid))
        dk = store.device_key_for(tid)
        if dk:
            devices[dk] = {"device_id": dk}
            from_dev.append((tid, dk))
        for col in ("P_emaildomain", "R_emaildomain"):
            dom = (t.get(col) or "").strip().lower()
            if dom:
                emails[dom] = {"domain": dom}
                if col == "P_emaildomain": purchaser.append((tid, dom))
        rg = t.get("addr1", "") or "NA"
        regions[rg] = {"region": rg}
        billed.append((tid, rg))
    def upsert_v(vtype, mapping):
        data = [(k, v) for k, v in mapping.items()]
        for i in range(0, len(data), B):
            try: conn.upsertVertices(vtype, data[i:i+B])
            except Exception as e:
                print(f"upsert {vtype} warn:", str(e)[:200]); break
            if (i // B + 1) % 5 == 0 or i + B >= len(data):
                print(f"  {vtype} {min(i+B, len(data))}/{len(data)}", flush=True)
        print(f"{vtype}: {len(data)}")
    def upsert_e(ftype, etype, ttype, pairs):
        for i in range(0, len(pairs), B):
            try: conn.upsertEdges(ftype, etype, ttype, [(a, b, {}) for a, b in pairs[i:i+B]])
            except Exception as e:
                print(f"upsert {etype} warn:", str(e)[:200]); break
            if (i // B + 1) % 5 == 0 or i + B >= len(pairs):
                print(f"  {etype} {min(i+B, len(pairs))}/{len(pairs)}", flush=True)
        print(f"{etype}: {len(pairs)}")
    if not args.skip_dims:
        upsert_v("Customer", customers); upsert_v("Card", cards)
        upsert_v("DeviceProfile", devices); upsert_v("EmailDomain", emails)
        upsert_v("BillingRegion", regions)
    upsert_v("Transaction", {t["TransactionID"]: {"txn_id": t["TransactionID"], "amt": t["_amt"], "ts": t["ts"],
        "channel": t.get("channel",""), "product_cd": t.get("ProductCD",""),
        "addr1": t.get("addr1",""), "risk_score": t["_risk"],
        "card_id": t["_card_id"]} for t in items})
    upsert_e("Customer", "OWNS", "Card", owns)
    upsert_e("Card", "MADE", "Transaction", made)
    upsert_e("Transaction", "FROM_DEVICE", "DeviceProfile", from_dev)
    upsert_e("Transaction", "PURCHASER_EMAIL", "EmailDomain", purchaser)
    upsert_e("Transaction", "BILLED_IN", "BillingRegion", billed)
    print("Done. Install gsql/schema.gsql + gsql/queries.gsql on Savanna, then run agent.")

if __name__ == "__main__":
    main()
