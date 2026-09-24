"""Live query smoke test. Usage: python scripts/probe_liveq.py"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from agent.config import TG_HOST, TG_USERNAME, TG_PASSWORD, TG_TGCLOUD, TG_API_TOKEN
from pyTigerGraph import TigerGraphConnection

conn = TigerGraphConnection(
    host=TG_HOST, graphname="FraudGraph", username=TG_USERNAME,
    password=TG_PASSWORD or None, tgCloud=TG_TGCLOUD)
if TG_API_TOKEN:
    conn.apiToken = TG_API_TOKEN

print("card_window:", str(conn.runInstalledQuery(
    "card_window", {"p_card_id": "C12382-K1"}, timeout=60))[:400])
print("device_neighbors:", str(conn.runInstalledQuery(
    "device_neighbors", {"p_device": "x"}, timeout=60))[:300])
print("closed_cases:", str(conn.runInstalledQuery(
    "closed_cases_by_pattern", {"p_pattern": "none"}, timeout=60))[:300])
