"""One-shot Savanna bootstrap: create graph + schema + install queries + load data.
Prereq: fill TG_HOST / TG_USERNAME / TG_PASSWORD (or TG_API_TOKEN) in .env.
Usage: python scripts/savanna_bootstrap.py [--skip-load] [--limit N]
"""
import re, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from agent.config import *

ROOT = Path(__file__).resolve().parent.parent

def statements(path: Path) -> list:
    """Split a .gsql file into runnable statements (drops comments)."""
    text = path.read_text(encoding="utf-8")
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    text = "\n".join(l for l in text.splitlines()
                     if not l.strip().startswith(("//", "--")))
    parts = re.split(r"(?m)^(?=CREATE\s+(?:VERTEX|UNDIRECTED\s+EDGE|DIRECTED\s+EDGE|QUERY|GRAPH)|^USE\s+GRAPH)", text)
    out = []
    for p in parts:
        if p is None:
            continue
        s = p.strip().rstrip(";")
        if not s:
            continue
        if not s.upper().startswith(("CREATE", "USE GRAPH", "INSTALL")):
            continue
        out.append(s)
    return out

def gsql(conn, stmt: str, label: str) -> bool:
    try:
        res = conn.gsql(stmt)
        low = str(res).lower()
        # INSTALL QUERY is async: progress text means "accepted, still building".
        if "start installing" in low or "about 1 minute" in low:
            print(f"  installing: {label} (async, verifying below)")
            return True
        if any(k in low for k in ("fail", "error", "invalid", "syntax", "encountered",
                                  "semantic check", "mismatched input", "no viable alternative")):
            if any(k in low for k in ("already exists", "duplicate", "conflict", "could not be created",
                                   "could not be found", "is used by another object", "failed to create",
                                   "have been installed already")):
                print(f"  exists: {label}"); return True
            print(f"  FAIL {label}: {str(res)[:300]}"); return False
        print(f"  ok: {label}")
        return True
    except Exception as e:
        msg = str(e)
        # INSTALL raises with progress text while the build runs server-side.
        if "start installing" in msg.lower() or "about 1 minute" in msg.lower():
            print(f"  installing: {label} (async, verifying below)")
            return True
        if any(k in msg.lower() for k in ("already exists", "duplicate", "exists",
                                          "is used by another object", "failed to create",
                                          "could not be found", "have been installed already",
                                          "conflict", "could not be created")):
            print(f"  exists: {label}"); return True
        print(f"  FAIL {label}: {msg[:300]}"); return False

def main() -> int:
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--skip-load", action="store_true")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--reschema", action="store_true",
                    help="drop graph (CASCADE) + vertex/edge types and recreate. "
                         "Only safe when no data loaded yet.")
    args = ap.parse_args()
    from pyTigerGraph import TigerGraphConnection
    try:
        conn = TigerGraphConnection(host=TG_HOST, graphname="", username=TG_USERNAME,
                                    password=TG_PASSWORD or None, tgCloud=TG_TGCLOUD)
        if TG_API_TOKEN: conn.apiToken = TG_API_TOKEN
        print("TigerGraph:", conn.getVersion())
    except Exception as e:
        print("Cannot reach TigerGraph — check .env TG_*:", str(e)[:300]); return 1
    ok = True
    if args.reschema:
        print("--- reschema: dropping graph + types (no data must be loaded) ---")
        for q in ("card_window", "device_neighbors", "region_history",
                  "card_history_stats", "email_fanout", "closed_cases_by_pattern",
                  "zz_devtest"):
            gsql(conn, f"USE GLOBAL\nDROP QUERY {q}", f"DROP QUERY {q}")
        gsql(conn, "USE GLOBAL\nDROP GRAPH FraudGraph CASCADE", "DROP GRAPH FraudGraph CASCADE")
        for e in ("CASE_DEVICE", "CASE_CONNECTED", "CASE_ON_CARD", "CASE_INVOLVES",
                  "CONNECTED_TO", "ON_CARD", "INVOLVES", "NEXT", "BILLED_IN",
                  "PURCHASER_EMAIL", "FROM_DEVICE", "MADE", "OWNS"):
            gsql(conn, f"USE GLOBAL\nDROP EDGE {e}", f"DROP EDGE {e}")
        for v in ("PolicyDoc", "InvestigationCase", "ClosedCase", "BillingRegion",
                  "EmailDomain", "DeviceProfile", "Transaction", "Card", "Customer"):
            gsql(conn, f"USE GLOBAL\nDROP VERTEX {v}", f"DROP VERTEX {v}")
    MEMBERS = ("Customer, Card, Transaction, DeviceProfile, EmailDomain, BillingRegion, "
               "ClosedCase, InvestigationCase, PolicyDoc, OWNS, MADE, FROM_DEVICE, PURCHASER_EMAIL, "
               "BILLED_IN, NEXT, INVOLVES, ON_CARD, CONNECTED_TO, CASE_INVOLVES, CASE_ON_CARD, "
               "CASE_CONNECTED, CASE_DEVICE")
    verts, edges = [], []
    for stmt in statements(ROOT / "gsql" / "schema.gsql"):
        if stmt.upper().startswith("CREATE GRAPH") or stmt.upper().startswith("USE GRAPH"):
            continue
        first = stmt.split("\n")[0][:70]
        # Savanna 4.x: VERTEX/EDGE DDL runs in GLOBAL scope; membership is set
        # at CREATE GRAPH time (ALTER GRAPH is not available on this endpoint).
        if not gsql(conn, f"USE GLOBAL\n{stmt}", first):
            ok = False; continue
        m = re.search(r"CREATE\s+VERTEX\s+(\w+)", stmt, re.I)
        if m:
            verts.append(m.group(1)); continue
        m = re.search(r"CREATE\s+(?:UNDIRECTED\s+|DIRECTED\s+)EDGE\s+(\w+)", stmt, re.I)
        if m:
            edges.append(m.group(1))
    gsql(conn, f"USE GLOBAL\nCREATE GRAPH FraudGraph ({MEMBERS})", "CREATE GRAPH FraudGraph (...)")
    # If the graph already existed but empty (no members attached), recreate it.
    # NOTE: check with a graph-scoped connection (global scope always looks non-empty).
    from pyTigerGraph import TigerGraphConnection as _TGC
    try:
        _gconn = _TGC(host=TG_HOST, graphname="FraudGraph", username=TG_USERNAME,
                      password=TG_PASSWORD or None, tgCloud=TG_TGCLOUD)
        if TG_API_TOKEN:
            _gconn.apiToken = TG_API_TOKEN
        sch = _gconn.getSchema()
        empty = not sch.get("VertexTypes") and not sch.get("EdgeTypes")
    except Exception:
        empty = False
    if empty:
        print("  graph exists but empty: recreating with members")
        # Draft (uninstalled) queries block DROP GRAPH: remove them first.
        # Safe: the graph has no schema members, so it cannot hold data.
        for q in ("card_window", "device_neighbors", "region_history",
                  "card_history_stats", "email_fanout", "closed_cases_by_pattern"):
            gsql(conn, f"USE GLOBAL\nDROP QUERY {q}", f"DROP QUERY {q}")
        if gsql(conn, "USE GLOBAL\nDROP GRAPH FraudGraph CASCADE", "DROP GRAPH FraudGraph (empty)"):
            ok &= gsql(conn, f"USE GLOBAL\nCREATE GRAPH FraudGraph ({MEMBERS})",
                       "CREATE GRAPH FraudGraph (...)")
        else:
            ok = False
    else:
        print("  graph exists with schema: keeping")
    for stmt in statements(ROOT / "gsql" / "queries.gsql"):
        if not stmt.upper().startswith("CREATE QUERY"):
            continue
        name = (re.search(r"CREATE\s+QUERY\s+(\w+)", stmt, re.I) or [None, "?"])[1]
        gsql(conn, f"USE GLOBAL\nDROP QUERY {name}", f"DROP QUERY {name} (refresh)")
        if not gsql(conn, f"USE GRAPH FraudGraph\n{stmt}", f"CREATE QUERY {name}"):
            ok = False; continue
        gsql(conn, f"USE GRAPH FraudGraph\nINSTALL QUERY {name}", f"INSTALL QUERY {name}")
    # INSTALL is async (~1 min per query on Savanna): poll until all 6 show up.
    import time as _time
    from pyTigerGraph import TigerGraphConnection as _TGC2
    want = {"card_window", "device_neighbors", "region_history",
            "card_history_stats", "email_fanout", "closed_cases_by_pattern"}
    for _ in range(20):
        try:
            _qc = _TGC2(host=TG_HOST, graphname="FraudGraph", username=TG_USERNAME,
                        password=TG_PASSWORD or None, tgCloud=TG_TGCLOUD)
            if TG_API_TOKEN:
                _qc.apiToken = TG_API_TOKEN
            have = set(_qc.listQueryNames() or [])
        except Exception:
            have = set()
        if want <= have:
            print("  installed queries verified:", sorted(have & want))
            break
        _time.sleep(15)
    else:
        print("  WARN: installed queries not all visible yet; re-run to verify")
        ok = False
    if not ok:
        print("Schema/query step had failures — fix in Savanna GSQL console, then re-run with --skip-load + loader.")
    if not args.skip_load:
        import subprocess
        cmd = [sys.executable, str(ROOT / "scripts" / "load_graph.py")]
        if args.limit: cmd += ["--limit", str(args.limit)]
        print("--- loading data ---")
        r = subprocess.run(cmd, cwd=str(ROOT))
        ok &= (r.returncode == 0)
    print("Bootstrap done. Verify: python -c \"from agent.mcp_client import is_live; print(is_live())\"")
    return 0 if ok else 1

if __name__ == "__main__":
    sys.exit(main())
