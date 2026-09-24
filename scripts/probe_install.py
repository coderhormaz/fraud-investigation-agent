"""Check INSTALL QUERY response shape. Usage: python scripts/probe_install.py"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from agent.config import TG_HOST, TG_USERNAME, TG_PASSWORD, TG_TGCLOUD
from pyTigerGraph import TigerGraphConnection

conn = TigerGraphConnection(
    host=TG_HOST, graphname="", username=TG_USERNAME,
    password=TG_PASSWORD or None, tgCloud=TG_TGCLOUD)
try:
    res = conn.gsql("USE GRAPH FraudGraph\nINSTALL QUERY closed_cases_by_pattern")
    print("RETURNED:")
    print(str(res)[:1500])
except Exception as e:
    print("RAISED:")
    print(str(e)[:1500])
