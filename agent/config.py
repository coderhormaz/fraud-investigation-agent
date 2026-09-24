"""Shared config loader. No secrets hardcoded."""
import os
from pathlib import Path
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")

def env(key: str, default: str = "") -> str:
    return os.getenv(key, default)

DATA_DIR = ROOT / env("DATA_DIR", "HHGOA_IEEE")
CASES_OUT_DIR = ROOT / env("CASES_OUT_DIR", "cases")
TRANSACTIONS_CSV = DATA_DIR / "transactions.csv"
IDENTITY_CSV = DATA_DIR / "identity.csv"
CLOSED_CSV = DATA_DIR / "closed_cases_history.csv"
CASE_PACK_CSV = DATA_DIR / "case_pack.csv"

TG_HOST = env("TG_HOST", "http://127.0.0.1")
TG_GRAPHNAME = env("TG_GRAPHNAME", "FraudGraph")
TG_USERNAME = env("TG_USERNAME", "tigergraph")
TG_PASSWORD = env("TG_PASSWORD", "tigergraph")
TG_API_TOKEN = env("TG_API_TOKEN", "")
TG_SECRET = env("TG_SECRET", "")  # GSQL secret (Savanna Database Secrets) for token auth
TG_TGCLOUD = env("TG_TGCLOUD", "false").lower() == "true"

GROQ_API_KEY = env("GROQ_API_KEY", "")
GROQ_BASE_URL = env("GROQ_BASE_URL", "https://api.groq.com/openai/v1")
LLM_MODEL = env("LLM_MODEL", "openai/gpt-oss-20b")
LLM_FALLBACK = env("LLM_FALLBACK_MODEL", "openai/gpt-oss-120b")

def _int(key: str, default: int) -> int:
    try: return int(env(key, str(default)) or default)
    except (ValueError, TypeError): return default

MAX_TOOL_CALLS = _int("MAX_TOOL_CALLS", 12)
# Optional shared-secret gate for the /investigate endpoint (unset = open, local-demo mode).
API_KEY = env("API_KEY", "")
