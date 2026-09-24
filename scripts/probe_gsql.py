"""Probe reverse-hop GSQL syntax variants on Savanna. Usage: python scripts/probe_gsql.py"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from agent.config import TG_HOST, TG_USERNAME, TG_PASSWORD, TG_TGCLOUD
from pyTigerGraph import TigerGraphConnection

conn = TigerGraphConnection(
    host=TG_HOST, graphname="", username=TG_USERNAME,
    password=TG_PASSWORD or None, tgCloud=TG_TGCLOUD)

VARIANTS = {
    "v_undirected": "Seed:s -(FROM_DEVICE)- Transaction:t",
    "v_rev_left": "Seed:s <-(FROM_DEVICE)- Transaction:t",
    "v_noalias": "Seed -(FROM_DEVICE)- Transaction:t",
    "v_fwd_txn": "Seed:s -(FROM_DEVICE)-> Transaction:t",
}

for name, hop in VARIANTS.items():
    qname = "zz_" + name
    conn.gsql("USE GLOBAL\nDROP QUERY " + qname)
    body = ("D={DeviceProfile.*}; Seed=SELECT d FROM D:d WHERE d.device_id==p; "
            "T=SELECT t FROM " + hop + " LIMIT 5; PRINT T;")
    stmt = ("USE GRAPH FraudGraph\nCREATE QUERY " + qname +
            "(STRING p) FOR GRAPH FraudGraph { " + body + " }")
    try:
        res = conn.gsql(stmt)
    except Exception as e:
        res = "EXC: " + str(e)
    print("=" * 20, name)
    print(str(res)[:600])
    conn.gsql("USE GLOBAL\nDROP QUERY " + qname)
