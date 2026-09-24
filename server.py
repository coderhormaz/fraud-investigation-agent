"""FastAPI server: run investigation + serve cases to UI/other clients.
Run: uvicorn server:app --port 8000
Set API_KEY in .env to require `X-API-Key` on POST /investigate (recommended
when exposed beyond localhost — each call scans ~590k rows).
"""
import re
from fastapi import FastAPI, HTTPException, Header
from pydantic import BaseModel
from pathlib import Path
import json, sys
sys.path.insert(0, str(Path(__file__).parent))
from agent import store, orchestrator, emit
from agent.config import CASES_OUT_DIR, API_KEY

app = FastAPI(title="HHGOA Fraud Investigation Agent")
CASE_RE = re.compile(r"^HHG-\d{3}$")

class RunReq(BaseModel):
    case_id: str

def _check_case_id(case_id: str) -> str:
    if not CASE_RE.match(case_id or ""):
        raise HTTPException(422, "case_id must look like HHG-001")
    return case_id

@app.get("/cases")
def list_cases():
    return sorted(p.stem for p in CASES_OUT_DIR.glob("HHG-*.json"))

@app.get("/cases/{case_id}")
def get_case(case_id: str):
    _check_case_id(case_id)
    p = CASES_OUT_DIR / f"{case_id}.json"
    if not p.exists(): raise HTTPException(404, "unknown case")
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        raise HTTPException(500, "stored case unreadable")

@app.post("/investigate")
def investigate(req: RunReq, x_api_key: str | None = Header(default=None)):
    if API_KEY and x_api_key != API_KEY:
        raise HTTPException(401, "missing or invalid X-API-Key")
    _check_case_id(req.case_id)
    rows = [r for r in store.pack() if r["case_id"] == req.case_id]
    if not rows: raise HTTPException(404, "case not in pack")
    try:
        ans = orchestrator.investigate(rows[0])
    except ValueError as e:
        raise HTTPException(422, str(e))
    except Exception:
        raise HTTPException(500, "investigation failed")
    errs = emit.validate(ans, store.txns())
    if errs: raise HTTPException(422, "; ".join(errs))
    CASES_OUT_DIR.mkdir(exist_ok=True)
    try:
        (CASES_OUT_DIR / f"{req.case_id}.json").write_text(json.dumps(ans, indent=2), encoding="utf-8")
    except OSError:
        raise HTTPException(500, "could not persist case")
    return ans

@app.get("/health")
def health():
    return {"ok": True}
