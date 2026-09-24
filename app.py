"""Analyst dashboard: investigation, case progression, evidence, uncertainty, actions.
Run: streamlit run app.py

Light/dark: follows the OS setting automatically (no forced theme). All custom
CSS is driven by variables with a prefers-color-scheme dark override.
"""
import html
import json
from pathlib import Path

import pandas as pd
import streamlit as st

import graph_view

ROOT = Path(__file__).parent
CASES_DIR = ROOT / "cases"

st.set_page_config(page_title="HHGOA Fraud Investigation", layout="wide")

THEME_CSS = """
@import url('https://fonts.googleapis.com/css2?family=Victor+Mono:wght@500;600;700&family=Imbue:wght@500;600;700&display=swap');

:root {
  --paper: oklch(0.985 0.006 160);
  --surface: oklch(1 0 0);
  --ink: oklch(0.24 0.02 160);
  --muted: oklch(0.44 0.025 160);
  --line: oklch(0.88 0.015 160);
  --brand: oklch(0.45 0.105 158);
  --brand-deep: oklch(0.38 0.10 158);
  --signal: oklch(0.93 0.20 105);
  --fraud: oklch(0.52 0.19 28);
  --fraud-bg: oklch(0.95 0.035 28);
  --ok-bg: oklch(0.94 0.05 158);
  --warn: oklch(0.55 0.13 80);
  --warn-bg: oklch(0.955 0.045 85);
  --route-l2: oklch(0.45 0.16 28);
  --mono: "Victor Mono", ui-monospace, SFMono-Regular, Menlo, monospace;
  --display: "Imbue", Georgia, "Times New Roman", serif;
}

@media (prefers-color-scheme: dark) {
  :root {
    --paper: oklch(0.27 0.02 160);
    --surface: oklch(0.33 0.025 160);
    --ink: oklch(0.93 0.012 160);
    --muted: oklch(0.74 0.02 160);
    --line: oklch(0.44 0.02 160);
    --brand: oklch(0.78 0.13 160);
    --brand-deep: oklch(0.38 0.10 158);
    --fraud: oklch(0.78 0.14 28);
    --fraud-bg: oklch(0.33 0.06 28);
    --ok-bg: oklch(0.30 0.06 158);
    --warn: oklch(0.80 0.13 82);
    --warn-bg: oklch(0.34 0.06 82);
    --route-l2: oklch(0.60 0.16 28);
  }
}

html, body, [data-testid="stAppViewContainer"] {
  background: var(--paper);
  color: var(--ink);
}

/* ---------- masthead ---------- */
.hhg-masthead {
  background: var(--brand-deep);
  color: #fff;
  border-radius: 12px;
  border-bottom: 3px solid var(--signal);
  padding: 1.25rem 1.5rem 1.1rem;
  margin-bottom: 1.25rem;
}
.hhg-masthead .wordmark {
  font-family: var(--display);
  font-weight: 600;
  font-size: 2rem;
  letter-spacing: -0.02em;
  line-height: 1;
  text-wrap: balance;
  margin: 0;
}
.hhg-masthead .wordmark .sig { color: var(--signal); }
.hhg-meta {
  font-family: var(--mono);
  font-size: 0.72rem;
  font-weight: 600;
  letter-spacing: 0.04em;
  text-transform: uppercase;
  color: var(--signal);
  margin: 0.5rem 0 0;
}
.hhg-tally {
  font-family: var(--mono);
  font-size: 0.72rem;
  font-weight: 500;
  letter-spacing: 0.04em;
  text-transform: uppercase;
  color: #fff;
  opacity: 0.92;
  margin: 0.35rem 0 0;
}

/* ---------- section labels ---------- */
.hhg-kicker {
  font-family: var(--mono);
  font-size: 0.72rem;
  font-weight: 700;
  letter-spacing: 0.04em;
  text-transform: uppercase;
  color: var(--brand);
  margin: 1.5rem 0 0.5rem;
}
.hhg-h2 {
  font-size: 1.15rem;
  font-weight: 650;
  letter-spacing: -0.01em;
  margin: 0 0 0.5rem;
  text-wrap: balance;
}
.hhg-prose { max-width: 75ch; line-height: 1.6; }

/* ---------- verdict banner (full border, no side stripe) ---------- */
.verdict {
  border: 1px solid var(--line);
  border-radius: 12px;
  padding: 0.9rem 1.1rem;
  display: flex;
  flex-wrap: wrap;
  gap: 0.35rem 0.9rem;
  align-items: baseline;
  margin-bottom: 0.9rem;
}
.verdict .v-label {
  font-family: var(--mono);
  font-weight: 700;
  font-size: 0.95rem;
  letter-spacing: 0.04em;
  text-transform: uppercase;
}
.verdict .v-sub { font-size: 0.9rem; color: var(--ink); }
.verdict-fraud { background: var(--fraud-bg); border-color: var(--fraud); }
.verdict-fraud .v-label { color: var(--fraud); }
.verdict-legit { background: var(--ok-bg); border-color: var(--brand); }
.verdict-legit .v-label { color: var(--brand); }
.verdict-uncertain { background: var(--warn-bg); border-color: var(--warn); }
.verdict-uncertain .v-label { color: var(--warn); }

/* ---------- probability scale ---------- */
.pscale { margin: 0 0 1.1rem; }
.pscale .track {
  position: relative;
  height: 10px;
  border: 1px solid var(--line);
  border-radius: 999px;
  background: var(--surface);
}
.pscale .fill {
  position: absolute; left: 0; top: 0; bottom: 0;
  border-radius: 999px;
  background: var(--brand);
}
.pscale .stop {
  position: absolute; top: -3px; bottom: -3px; width: 2px;
  background: var(--muted);
}
.pscale .marker {
  position: absolute; top: -5px; width: 3px; height: 18px;
  background: var(--ink); border-radius: 2px;
}
.pscale .cap {
  font-family: var(--mono);
  font-size: 0.72rem;
  letter-spacing: 0.04em;
  text-transform: uppercase;
  color: var(--muted);
  margin-top: 0.35rem;
}

/* ---------- stat strip ---------- */
.statstrip {
  display: flex; flex-wrap: wrap;
  border-top: 1px solid var(--line);
  border-bottom: 1px solid var(--line);
  margin-bottom: 0.5rem;
}
.statstrip .stat {
  flex: 1 1 140px;
  padding: 0.6rem 1rem 0.6rem 0;
  margin-right: 1rem;
}
.statstrip .stat + .stat { border-left: 1px solid var(--line); padding-left: 1rem; }
.statstrip .k {
  font-family: var(--mono);
  font-size: 0.68rem; font-weight: 700;
  letter-spacing: 0.04em; text-transform: uppercase;
  color: var(--muted);
}
.statstrip .v { font-size: 1.05rem; font-weight: 650; letter-spacing: -0.01em; }

/* ---------- timeline (ordered flow, numbers earned) ---------- */
.timeline { list-style: none; margin: 0.25rem 0 0; padding: 0; display: flex; flex-wrap: wrap; gap: 0.4rem 0; }
.timeline li {
  font-family: var(--mono);
  font-size: 0.72rem; font-weight: 600;
  letter-spacing: 0.04em; text-transform: uppercase;
  color: var(--ink);
  display: flex; align-items: center; gap: 0.45rem;
}
.timeline li .n {
  display: inline-flex; align-items: center; justify-content: center;
  width: 1.35rem; height: 1.35rem;
  border: 1px solid var(--brand); border-radius: 999px;
  color: var(--brand); font-size: 0.7rem;
}
.timeline li + li::before { content: "→"; color: var(--muted); margin: 0 0.55rem; }

/* ---------- chips ---------- */
.chip {
  display: inline-block;
  font-family: var(--mono);
  font-size: 0.68rem; font-weight: 700;
  letter-spacing: 0.04em; text-transform: uppercase;
  border: 1px solid var(--line);
  border-radius: 999px;
  padding: 0.1rem 0.55rem;
  margin: 0 0.3rem 0.3rem 0;
  white-space: nowrap;
}
.chip-auto { color: var(--brand); border-color: var(--brand); }
.chip-l1 { color: var(--warn); border-color: var(--warn); background: var(--warn-bg); }
.chip-l2 { color: #fff; border-color: var(--route-l2); background: var(--route-l2); }
.action-row { margin: 0 0 0.45rem; font-size: 0.92rem; line-height: 1.5; }

/* ---------- case graph ---------- */
.gsvg {
  width: 100%; height: auto;
  background: var(--surface);
  border: 1px solid var(--line);
  border-radius: 12px;
  padding: 10px;
}
.gsvg path { fill: none; stroke: var(--muted); stroke-width: 1.5; }
.gsvg path.ge-dash { stroke-dasharray: 5 4; }
.gsvg path.ge-hot { stroke-width: 2.5; }
.gsvg.v-fraud path.ge-hot { stroke: var(--fraud); }
.gsvg.v-legit path.ge-hot { stroke: var(--brand); }
.gsvg.v-unc path.ge-hot { stroke: var(--warn); }
.gn rect { fill: var(--surface); stroke: var(--line); stroke-width: 1.5; }
.gn:hover rect { stroke-width: 3; }
.gn .t1 {
  fill: var(--ink);
  font-family: var(--mono);
  font-size: 12.5px; font-weight: 700;
}
.gn .t2 {
  fill: var(--muted);
  font-family: var(--mono);
  font-size: 10px; font-weight: 500;
}
.gn-case rect { fill: var(--brand-deep); stroke: var(--brand-deep); }
.gn-case .t1 { fill: #fff; }
.gn-case .t2 { fill: #fff; opacity: 0.8; }
.gn-card rect { stroke: var(--brand); }
.gn-device rect { stroke: var(--warn); fill: var(--warn-bg); }
.gn-prior rect { stroke-dasharray: 4 3; }
.gn.is-flag rect, .gn.is-first rect { stroke-width: 2.5; }
/* Flagged/first rings follow the verdict — red must never mark a cleared case */
.gsvg.v-fraud .gn.is-flag rect { stroke: var(--fraud); }
.gsvg.v-legit .gn.is-flag rect { stroke: var(--brand); }
.gsvg.v-unc .gn.is-flag rect { stroke: var(--warn); }
.gn.is-first rect { stroke: var(--warn); }
.glegend {
  font-family: var(--mono);
  font-size: 0.7rem; font-weight: 600;
  letter-spacing: 0.04em; text-transform: uppercase;
  color: var(--muted);
  display: flex; flex-wrap: wrap; gap: 0.4rem 1rem;
  margin: 0.5rem 0 0;
}
.glegend .sw {
  display: inline-block; width: 0.65rem; height: 0.65rem;
  border-radius: 3px; border: 1px solid var(--line);
  margin-right: 0.3rem; vertical-align: baseline;
}
.sw-case { background: var(--brand-deep); }
.sw-card { border-color: var(--brand) !important; }
.sw-txn { background: var(--surface); }
.sw-share { background: var(--warn-bg); }
.sw-prior { background: transparent; border-style: dashed !important; }
.glegend .swline {
  display: inline-block; width: 0.9rem; height: 0;
  border-top: 2.5px solid var(--brand);
  margin-right: 0.3rem; vertical-align: middle;
}
.glegend .swline-v-fraud { border-color: var(--fraud); }
.glegend .swline-v-unc { border-color: var(--warn); }

/* ---------- txn timeline ---------- */
.tsvg {
  width: 100%; height: auto;
  background: var(--surface);
  border: 1px solid var(--line);
  border-radius: 12px;
  padding: 10px;
}
.tb rect { fill: var(--brand); opacity: 0.7; }
.tb-first rect { fill: var(--warn); }
/* Flagged bar follows the verdict for the same reason as the graph ring */
.tsvg.v-fraud .tb-flag rect { fill: var(--fraud); }
.tsvg.v-legit .tb-flag rect { fill: var(--brand); }
.tsvg.v-unc .tb-flag rect { fill: var(--warn); }
.tsvg text { font-family: var(--mono); text-anchor: middle; }
.t-amt { font-size: 11px; font-weight: 700; fill: var(--ink); }
.t-ts { font-size: 10px; fill: var(--muted); }
.t-axis { stroke: var(--line); stroke-width: 1; }
.gcap {
  font-family: var(--mono);
  font-size: 0.7rem; letter-spacing: 0.02em;
  color: var(--muted); margin: 0.4rem 0 0;
}

/* ---------- decision journey ---------- */
.journey {
  display: flex; flex-wrap: wrap;
  border: 1px solid var(--line); border-radius: 12px;
  background: var(--surface);
  margin-bottom: 1rem;
}
.jstep { flex: 1 1 200px; padding: 0.8rem 1rem; }
.jstep + .jstep { border-left: 1px solid var(--line); }
.jstep .jk {
  font-family: var(--mono);
  font-size: 0.68rem; font-weight: 700;
  letter-spacing: 0.04em; text-transform: uppercase;
  color: var(--muted);
}
.jstep .jv { font-size: 1.3rem; font-weight: 700; letter-spacing: -0.01em; margin: 0.15rem 0; }
.jstep .jd { font-size: 0.85rem; color: var(--ink); line-height: 1.5; }

/* ---------- policy strip ---------- */
.pstrip { display: flex; flex-wrap: wrap; gap: 0.4rem; margin: 0.4rem 0 0.2rem; }
.pol {
  font-family: var(--mono);
  font-size: 0.72rem; font-weight: 600;
  letter-spacing: 0.04em;
  border: 1px solid var(--line); color: var(--muted);
  border-radius: 8px; padding: 0.25rem 0.6rem;
}
.pol.on { border-color: var(--brand); color: var(--brand); font-weight: 700; }

/* ---------- SAR narrative ---------- */
.sar {
  border: 1px solid var(--line);
  border-radius: 12px;
  background: var(--surface);
  padding: 0.9rem 1.1rem;
  max-width: 75ch;
  line-height: 1.6;
}
.sar-file-yes { color: var(--fraud); font-weight: 700; }
.sar-file-no { color: var(--brand); font-weight: 700; }
.kv { display: grid; grid-template-columns: 11rem 1fr; gap: 0.15rem 0.8rem; font-size: 0.9rem; }
.kv dt { font-family: var(--mono); font-size: 0.7rem; font-weight: 700; letter-spacing: 0.04em; text-transform: uppercase; color: var(--muted); padding-top: 0.15rem; }
.kv dd { margin: 0; }
@media (max-width: 640px) {
  .kv { grid-template-columns: 1fr; }
  .jstep + .jstep { border-left: none; border-top: 1px solid var(--line); }
}

/* ---------- keyboard focus: never invisible ---------- */
:focus-visible {
  outline: 2px solid var(--brand);
  outline-offset: 2px;
  border-radius: 4px;
}

/* ---------- sidebar queue distribution ---------- */
.distbar {
  display: flex; height: 10px;
  border: 1px solid var(--line);
  border-radius: 999px; overflow: hidden;
  margin: 0.5rem 0 0.2rem;
  background: var(--paper);
}
.distbar i { display: block; height: 100%; }
.dist-fraud { background: var(--fraud); }
.dist-legit { background: var(--brand); }
.dist-unc { background: var(--warn); }
.distcap {
  font-family: var(--mono);
  font-size: 0.68rem; font-weight: 600;
  letter-spacing: 0.04em; text-transform: uppercase;
  color: var(--muted);
}

/* ---------- sidebar (second neutral layer) ---------- */
[data-testid="stSidebar"] { background: var(--surface); border-right: 1px solid var(--line); }
.side-kicker {
  font-family: var(--mono);
  font-size: 0.7rem; font-weight: 700;
  letter-spacing: 0.04em; text-transform: uppercase;
  color: var(--brand);
}
.side-note { font-size: 0.8rem; color: var(--muted); line-height: 1.5; }

/* ---------- tabs: brand-active, mono labels ---------- */
[data-testid="stTabs"] div[data-testid="stTab"] p {
  font-family: var(--mono);
  font-size: 0.74rem;
  font-weight: 600;
  letter-spacing: 0.04em;
  text-transform: uppercase;
}
[data-testid="stTabs"] div[data-testid="stTab"][aria-selected="true"] p {
  color: var(--brand) !important;
}
[data-testid="stTabs"] .react-aria-SelectionIndicator {
  background: var(--brand) !important;
}

/* ---------- segmented control: brand-active ---------- */
[data-testid="stButtonGroup"] button[data-selected="true"] {
  border-color: var(--brand) !important;
}
[data-testid="stButtonGroup"] button[data-selected="true"] p {
  color: var(--brand) !important;
}

/* ---------- buttons: one vocabulary ---------- */
.stButton > button {
  border: 1px solid var(--brand) !important;
  border-radius: 8px !important;
  font-weight: 600 !important;
  transition: background-color 150ms ease-out, color 150ms ease-out;
}
.stButton > button:hover { background: var(--ok-bg) !important; }
.stButton > button[kind="primary"], .stButton > button[data-testid="stBaseButton-primary"] {
  background: var(--signal) !important;
  color: var(--brand-deep) !important;
  border-color: var(--brand-deep) !important;
}

@media (prefers-reduced-motion: reduce) {
  * { transition: none !important; animation: none !important; }
}
"""

VERDICT_STYLE = {
    "fraud": ("■", "FRAUD", "verdict-fraud"),
    "legitimate": ("●", "LEGITIMATE", "verdict-legit"),
    "uncertain": ("▲", "UNCERTAIN", "verdict-uncertain"),
}
SOURCE_TAG = {
    "graph": "◈ GRAPH",
    "document": "▤ DOCUMENT",
    "customer": "○ CUSTOMER",
    "external": "◇ EXTERNAL",
}
ROUTE_CHIP = {"auto": "chip-auto", "L1": "chip-l1", "L2": "chip-l2"}
POLICY_ORDER = [f"R{i}" for i in range(1, 11)] + ["3a"]


@st.cache_data
def load_case(case_id: str) -> dict:
    return json.loads((CASES_DIR / f"{case_id}.json").read_text(encoding="utf-8"))


@st.cache_data
def queue_rows() -> list:
    rows = []
    for p in sorted(CASES_DIR.glob("HHG-*.json")):
        try:
            a = json.loads(p.read_text(encoding="utf-8"))
            c = a["case"]
        except (OSError, ValueError, KeyError):
            continue
        snap = c.get("graph_snapshot", {}) or {}
        rows.append({
            "case": p.stem,
            "verdict": c.get("verdict", "?"),
            "pattern": c.get("pattern", "?"),
            "p_initial": c.get("initial_probability", c.get("fraud_probability", 0.0)),
            "p_final": c.get("fraud_probability", 0.0),
            "exposure": c.get("exposure_usd", 0.0),
            "status": c.get("status", "?"),
            "policies": len(c.get("policy_trace", [])),
            "graph": f"{len(snap.get('nodes', []))}n/{len(snap.get('edges', []))}e",
        })
    return rows


def _esc(s: object) -> str:
    return html.escape("" if s is None else str(s))


st.markdown(f"<style>{THEME_CSS}</style>", unsafe_allow_html=True)

rows = queue_rows()
tally: dict = {}
for r in rows:
    tally[r["verdict"]] = tally.get(r["verdict"], 0) + 1
tally_txt = " · ".join(f"{_esc(k)} {v}" for k, v in sorted(tally.items())) or "no verdicts yet"
st.markdown(
    "<div class='hhg-masthead'>"
    "<p class='wordmark'>HHGOA <span class='sig'>·</span> Fraud Investigation</p>"
    "<p class='hhg-meta'>TigerGraph + GraphRAG + policy-gated next-best-action · IEEE-CIS · 20 exam cases</p>"
    f"<p class='hhg-tally'>Case queue — {_esc(len(rows))} cases · {tally_txt}</p>"
    "</div>",
    unsafe_allow_html=True,
)

case_ids = [r["case"] for r in rows]
if "case_id" not in st.session_state or st.session_state.case_id not in case_ids:
    st.session_state.case_id = case_ids[0] if case_ids else None

with st.sidebar:
    st.markdown("<p class='side-kicker'>Case queue</p>", unsafe_allow_html=True)
    if st.button("↻ Refresh case list", use_container_width=True):
        st.cache_data.clear()
        st.rerun()
    if not case_ids:
        st.warning("No cases yet. Run `python scripts/run_cases.py` first.")
        st.stop()
    picked = st.selectbox(
        "Case",
        case_ids,
        index=case_ids.index(st.session_state.case_id),
        label_visibility="collapsed",
    )
    st.session_state.case_id = picked
    total = max(1, len(case_ids))
    segs = "".join(
        f"<i class='dist-{cls}' style='width:{tally.get(v, 0) / total * 100:.1f}%'></i>"
        for v, cls in (("fraud", "fraud"), ("legitimate", "legit"), ("uncertain", "unc")))
    st.markdown(f"<div class='distbar' role='img' aria-label='Queue mix: {tally_txt}'>{segs}</div>",
                unsafe_allow_html=True)
    st.markdown(f"<p class='distcap'>{tally_txt}</p>", unsafe_allow_html=True)
    st.markdown(
        "<p class='side-note'>Policy R1–R10 enforced deterministically; "
        "the LLM writes prose only. Stop bands: decide at p ≤ 0.15 or p ≥ 0.85, "
        "otherwise gather evidence.</p>",
        unsafe_allow_html=True,
    )

case_id = st.session_state.case_id
a = load_case(case_id)
c = a["case"]

symbol, label, cls = VERDICT_STYLE.get(c["verdict"], ("○", _esc(c["verdict"]), ""))
st.markdown(
    f"<div class='verdict {cls}'>"
    f"<span class='v-label'>{symbol} {label}</span>"
    f"<span class='v-sub'>{_esc(c['pattern'])} · {_esc(c['status'])}</span>"
    "</div>",
    unsafe_allow_html=True,
)

p = min(1.0, max(0.0, float(c["fraud_probability"])))
st.markdown(
    "<div class='pscale'><div class='track'>"
    f"<div class='fill' style='width:{p * 100:.1f}%'></div>"
    "<div class='stop' style='left:15%'></div>"
    "<div class='stop' style='left:85%'></div>"
    f"<div class='marker' style='left:calc({p * 100:.1f}% - 1px)'></div>"
    "</div>"
    f"<div class='cap'>Fraud probability {p:.2f} — stop bands ≤ 0.15 / ≥ 0.85</div></div>",
    unsafe_allow_html=True,
)

st.markdown(
    "<div class='statstrip'>"
    f"<div class='stat'><div class='k'>Exposure</div><div class='v'>${c['exposure_usd']:,.2f}</div></div>"
    f"<div class='stat'><div class='k'>Affected txns</div><div class='v'>{len(c['affected_txn_ids'])}</div></div>"
    f"<div class='stat'><div class='k'>Tool calls</div><div class='v'>{_esc(a['tool_calls'])}</div></div>"
    f"<div class='stat'><div class='k'>Latency</div><div class='v'>{_esc(a['latency_s'])}s</div></div>"
    "</div>",
    unsafe_allow_html=True,
)

st.markdown("<p class='hhg-kicker'>Summary</p>", unsafe_allow_html=True)
st.markdown(f"<p class='hhg-prose'>{_esc(c['summary'])}</p>", unsafe_allow_html=True)
if c.get("pattern_description"):
    st.markdown("<p class='hhg-kicker'>Pattern note</p>", unsafe_allow_html=True)
    st.markdown(f"<p class='hhg-prose'>{_esc(c['pattern_description'])}</p>",
                unsafe_allow_html=True)

st.markdown("<p class='hhg-kicker'>Investigation timeline</p>", unsafe_allow_html=True)
steps = ["Trigger"]
if c.get("trigger_type"):
    steps = [f"Trigger ({_esc(c['trigger_type'])})"]
steps.append(f"Evidence ({len(c['evidence'])} items)")
if a["evidence_requests"]:
    steps.append(f"Verify ({_esc(a['evidence_requests'][0]['type'])})")
steps += ["Final actions", "Case record"]
st.markdown(
    "<ol class='timeline'>"
    + "".join(f"<li><span class='n'>{i}</span>{s}</li>" for i, s in enumerate(steps, 1))
    + "</ol>",
    unsafe_allow_html=True,
)

t_graph, t_ev, t_dec, t_act, t_sar, t_queue = st.tabs(
    ["Graph", "Evidence", "Decision", "Next-best action", "SAR", "Queue"])

with t_graph:
    snap = c.get("graph_snapshot", {}) or {}
    st.markdown("<p class='hhg-h2'>Investigation graph</p>", unsafe_allow_html=True)
    st.markdown(
        "<p class='hhg-prose'>Every node is a recorded entity from this case's memory record — "
        "solid edges are traversal steps the agent took, dashed edges are retrieved similar "
        "prior cases. Hover any node for detail.</p>",
        unsafe_allow_html=True,
    )
    st.markdown(graph_view.render_case_graph(snap, c["verdict"]), unsafe_allow_html=True)
    st.markdown("<p class='hhg-h2' style='margin-top:1.2rem'>Exposure timeline</p>",
                unsafe_allow_html=True)
    st.markdown(graph_view.render_txn_timeline(snap, c["verdict"]), unsafe_allow_html=True)
    affected_txt = (f"{len(c['affected_txn_ids'])}: "
                    f"{_esc(', '.join(c['affected_txn_ids'][:12]))}"
                    if c["affected_txn_ids"] else "— none (alert cleared)")
    st.markdown("<dl class='kv' style='margin-top:1rem'>"
                f"<dt>Affected txns</dt><dd>{affected_txt}</dd>"
                f"<dt>Connected cards</dt><dd>{_esc(', '.join(c['connected_card_ids'])) or '—'}</dd>"
                f"<dt>Device profiles</dt><dd>{_esc(', '.join(c['connected_device_profiles'])) or '—'}</dd>"
                f"<dt>First suspicious</dt><dd>{_esc(c['first_suspicious_txn_id']) or '—'}</dd>"
                f"<dt>Written to graph</dt><dd>{_esc(c['written_to_graph'])} "
                f"({_esc(c['graph_case_id'])}) · tokens={_esc(a['tokens'])}</dd>"
                "</dl>",
                unsafe_allow_html=True)

with t_ev:
    st.markdown(
        f"<p class='hhg-prose'>Uncertainty: p={p:.2f} — {_esc(a['stop_reason'])}</p>",
        unsafe_allow_html=True,
    )
    for i, e in enumerate(c["evidence"], 1):
        tag = SOURCE_TAG.get(e["source"], _esc(e["source"]).upper())
        with st.expander(f"{i}. [{tag}] {e['claim'][:110]}"):
            st.write(e["claim"])
            st.code(e["ref"], language="text")
            if e["entity_ids"]:
                st.caption("Entities: " + ", ".join(e["entity_ids"][:12]))
    if a["evidence_requests"]:
        st.info(
            "Evidence requested: "
            + "; ".join(
                f"{r['type']} → {r['assumed_response'][:120]}"
                for r in a["evidence_requests"]
            )
        )
    st.caption(
        "Prior cases retrieved: " + (", ".join(c["similar_prior_cases"]) or "none")
    )

with t_dec:
    p0 = float(c.get("initial_probability", p))
    delta = p - p0
    if a["evidence_requests"]:
        verify_txt = (f"{_esc(a['evidence_requests'][0]['type'])} — "
                      f"{_esc(a['evidence_requests'][0]['assumed_response'][:140])}")
    else:
        verify_txt = "No verification needed — decided on graph evidence alone."
    st.markdown(
        "<div class='journey'>"
        f"<div class='jstep'><div class='jk'>1 · Assess</div><div class='jv'>{p0:.2f}</div>"
        f"<div class='jd'>Initial score from detectors before any verification.</div></div>"
        f"<div class='jstep'><div class='jk'>2 · Verify</div><div class='jv'>"
        f"{'GATE' if a['evidence_requests'] else 'SKIP'}</div>"
        f"<div class='jd'>{verify_txt}</div></div>"
        f"<div class='jstep'><div class='jk'>3 · Decide</div><div class='jv'>{p:.2f}</div>"
        f"<div class='jd'>{symbol} {label} — moved {delta:+.2f} through verification.</div></div>"
        "</div>",
        unsafe_allow_html=True,
    )
    trace = c.get("policy_trace", []) or []
    cited = {t["policy"]: t for t in trace}
    chips = []
    for pol in POLICY_ORDER:
        if pol in cited:
            t = cited[pol]
            tip = _esc(f"{pol}: {', '.join(t['actions'])} ({'/'.join(t['stages'])})")
            chips.append(f"<span class='pol on' title='{tip}'>{pol} ✓</span>")
        else:
            chips.append(f"<span class='pol'>{pol}</span>")
    st.markdown("<p class='hhg-h2'>Policies cited by this decision</p>", unsafe_allow_html=True)
    st.markdown(f"<div class='pstrip'>{''.join(chips)}</div>", unsafe_allow_html=True)
    st.caption("Only policies the engine actually cited light up — hover for the actions. "
               "Nothing is inferred.")
    st.markdown(f"<p class='hhg-prose'>What changed: {_esc(a['next_best_actions']['what_changed'])}</p>",
                unsafe_allow_html=True)

with t_act:
    col1, col2 = st.columns(2)
    with col1:
        st.markdown("<p class='hhg-h2'>Before evidence (initial)</p>", unsafe_allow_html=True)
        for x in a["next_best_actions"]["initial"]:
            chip = ROUTE_CHIP.get(x["route"], "chip-auto")
            st.markdown(
                f"<p class='action-row'><span class='chip {chip}'>{_esc(x['route'])}</span>"
                f"<code>{_esc(x['action'])}</code> — {_esc(x['reason'])}</p>",
                unsafe_allow_html=True,
            )
    with col2:
        st.markdown("<p class='hhg-h2'>After evidence (final)</p>", unsafe_allow_html=True)
        for x in a["next_best_actions"]["final"]:
            chip = ROUTE_CHIP.get(x["route"], "chip-auto")
            st.markdown(
                f"<p class='action-row'><span class='chip {chip}'>{_esc(x['route'])}</span>"
                f"<code>{_esc(x['action'])}</code> — {_esc(x['reason'])}</p>",
                unsafe_allow_html=True,
            )
    st.caption("What changed: " + a["next_best_actions"]["what_changed"])

with t_sar:
    s = a["sar"]
    filed = "YES" if s["file"] else "NO"
    fcls = "sar-file-yes" if s["file"] else "sar-file-no"
    fsym = "■" if s["file"] else "●"
    st.markdown(
        f"<p>File report: <span class='{fcls}'>{fsym} {filed}</span> — {_esc(s['reason'])}</p>",
        unsafe_allow_html=True,
    )
    if s["file"]:
        st.markdown(f"<div class='sar'>{_esc(s['narrative'])}</div>", unsafe_allow_html=True)
        st.caption(
            f"Subjects: {', '.join(s['subjects'])} · Total ${s['total_amount_usd']:,.2f} · "
            f"{' → '.join(s['activity_dates'])}"
        )

with t_queue:
    st.markdown("<p class='hhg-h2'>Portfolio triage — all 20 exam cases</p>",
                unsafe_allow_html=True)
    choice = st.segmented_control(
        "Verdict filter",
        ["all", "fraud", "legitimate", "uncertain"],
        default="all",
        label_visibility="collapsed",
    )
    qdf = pd.DataFrame(rows)
    if choice != "all":
        qdf = qdf[qdf["verdict"] == choice]
    sel = st.dataframe(
        qdf,
        hide_index=True,
        use_container_width=True,
        selection_mode="single-row",
        on_select="rerun",
        column_config={
            "case": "Case",
            "verdict": "Verdict",
            "pattern": "Pattern",
            "p_initial": st.column_config.NumberColumn("p₀", format="%.2f"),
            "p_final": st.column_config.ProgressColumn(
                "p final", format="%.2f", min_value=0.0, max_value=1.0),
            "exposure": st.column_config.NumberColumn("Exposure $", format="$%.2f"),
            "status": "Status",
            "policies": st.column_config.NumberColumn("#policies"),
            "graph": "Graph",
        },
    )
    picked_rows = (sel.get("selection", {}) or {}).get("rows", [])
    if picked_rows:
        want = qdf.iloc[picked_rows[0]]["case"]
        if want != st.session_state.case_id:
            st.session_state.case_id = want
            st.rerun()
    st.caption("Select a row to open the case. p₀ → p final shows how verification moved the score.")
