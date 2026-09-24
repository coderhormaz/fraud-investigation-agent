"""Theme-aware SVG renderers for the analyst dashboard.

Pure functions over the memorized ``graph_snapshot`` — no data access, no LLM,
no new dependencies. All color comes from the dashboard CSS variables so the
output follows light/dark mode automatically.
"""
import html

COL_W, ROW_H = 236, 66
NODE_W, NODE_H = 200, 50


def _esc(s: object) -> str:
    return html.escape("" if s is None else str(s))


def _short(s: str, n: int = 24) -> str:
    s = str(s)
    return s if len(s) <= n else s[: n - 1] + "…"


def render_case_graph(snapshot: dict, verdict: str = "") -> str:
    """Layered CASE -> CARD -> TXNs -> shared origin + prior cases network."""
    nodes = snapshot.get("nodes", []) if snapshot else []
    edges = snapshot.get("edges", []) if snapshot else []
    if not nodes:
        return "<p class='hhg-prose'>No graph snapshot recorded for this case.</p>"
    by_id = {n["id"]: n for n in nodes}

    case_ns = [n for n in nodes if n["kind"] == "case"]
    card_ns = [n for n in nodes if n["kind"] == "card"]
    txn_ns = [n for n in nodes if n["kind"] == "txn"]
    share_ns = [n for n in nodes if n["kind"] in ("device",)]
    share_ns += [n for n in card_ns[1:]]
    subject = card_ns[0] if card_ns else None
    prior_ns = [n for n in nodes if n["kind"] == "prior"]
    txn_ns.sort(key=lambda n: (not n.get("flagged", False), n["id"]))

    cols: list[list[dict]] = [
        case_ns + prior_ns,
        [subject] if subject else [],
        txn_ns,
        share_ns,
    ]
    pos = {}
    for xi, col in enumerate(cols):
        for yi, n in enumerate(col):
            pos[n["id"]] = (40 + xi * COL_W, 30 + yi * ROW_H)
    width = 40 * 2 + (len([c for c in cols if c]) - 1) * COL_W + NODE_W
    height = max(len(c) for c in cols if c) * ROW_H + 40

    # The attack path — case → subject card → flagged/first-suspicious txns —
    # renders hot so the eye follows the story at a glance. Color follows the
    # verdict: fraud red for fraud, brand green otherwise.
    hot = set()
    if case_ns:
        hot.add(case_ns[0]["id"])
    if subject:
        hot.add(subject["id"])
    for n in txn_ns:
        if n.get("flagged") or n.get("first"):
            hot.add(n["id"])
    vcls = {"fraud": "v-fraud", "legitimate": "v-legit", "uncertain": "v-unc"}.get(
        verdict, "v-legit")

    def edge_path(a: str, b: str, label: str, dashed: bool = False) -> str:
        if a not in pos or b not in pos:
            return ""
        tip = (f"<title>{_esc(by_id.get(a, {}).get('label', a))} → "
               f"{_esc(by_id.get(b, {}).get('label', b))}"
               f"{(' — ' + _esc(label)) if label else ''}</title>")
        cls = "ge-dash" if dashed else ("ge-hot" if (a in hot and b in hot) else "")
        if pos[a][0] == pos[b][0]:
            # Stacked in one column (case → prior cases): straight vertical
            # connector. A bezier here would loop out and back as scribble.
            x = pos[a][0] + NODE_W / 2
            down = pos[b][1] > pos[a][1]
            y1 = pos[a][1] + (NODE_H if down else 0)
            y2 = pos[b][1] + (0 if down else NODE_H)
            return (f"<path class='{cls}' d='M{x:.0f},{y1:.0f} L{x:.0f},{y2:.0f}'>"
                    f"{tip}</path>")
        x1, y1 = pos[a][0] + NODE_W, pos[a][1] + NODE_H / 2
        x2, y2 = pos[b][0], pos[b][1] + NODE_H / 2
        mx = (x1 + x2) / 2
        return (f"<path class='{cls}' d='M{x1:.0f},{y1:.0f} C{mx:.0f},{y1:.0f} "
                f"{mx:.0f},{y2:.0f} {x2:.0f},{y2:.0f}'>{tip}</path>")

    parts = [f"<svg class='gsvg {vcls}' viewBox='0 0 {width} {height}' role='img' "
             f"aria-label='Case investigation graph'>"]
    for e in edges:
        dashed = by_id.get(e["to"], {}).get("kind") == "prior"
        parts.append(edge_path(e["from"], e["to"], e.get("label", ""), dashed))
    for nid, (x, y) in pos.items():
        n = by_id[nid]
        kind = n["kind"]
        mark, extra = "", ""
        if n.get("flagged"):
            mark, extra = " ●", " is-flag"
        elif n.get("first"):
            mark, extra = " ◆", " is-first"
        label = _short(n.get("label", nid), 26) + mark
        detail = _short(n.get("detail", ""), 30)
        ttl = f"<title>{_esc(n.get('label', nid))} — {_esc(n.get('detail', ''))}</title>"
        parts.append(
            f"<g class='gn gn-{kind}{extra}'>{ttl}"
            f"<rect x='{x}' y='{y}' width='{NODE_W}' height='{NODE_H}' rx='9'/>"
            f"<text class='t1' x='{x + 12}' y='{y + 21}'>{_esc(label)}</text>"
            f"<text class='t2' x='{x + 12}' y='{y + 37}'>{_esc(detail)}</text></g>")
    parts.append("</svg>")
    parts.append(
        "<div class='glegend'>"
        "<span><i class='sw sw-case'></i>case</span>"
        "<span><i class='sw sw-card'></i>card</span>"
        "<span><i class='sw sw-txn'></i>transaction</span>"
        "<span><i class='sw sw-share'></i>shared origin</span>"
        "<span><i class='sw sw-prior'></i>prior case</span>"
        "<span>● flagged</span><span>◆ first suspicious</span>"
        f"<span><i class='swline swline-{vcls}'></i>attack path</span>"
        "</div>")
    return "\n".join(parts)


def render_txn_timeline(snapshot: dict, verdict: str = "") -> str:
    """Amount-over-time bars for in-scope (or flagged) transactions."""
    nodes = snapshot.get("nodes", []) if snapshot else []
    txns = [n for n in nodes
            if n["kind"] == "txn" and (n.get("in_scope") or n.get("flagged"))]
    if not txns:
        return "<p class='hhg-prose'>No in-scope transactions on this case.</p>"
    txns.sort(key=lambda n: (n.get("ts") or "", n["id"]))
    dates = {str(n.get("ts") or "")[:10] for n in txns if n.get("ts")}
    same_day = len(dates) == 1

    def short_ts(ts: str) -> str:
        ts = str(ts)
        if same_day and len(ts) > 11:
            return ts[11:]  # HH:MM — full date moves to the caption
        return ts[:10] if len(ts) > 12 else ts
    amts = [float(n.get("amt") or 0) for n in txns]
    peak = max(amts) or 1.0
    bw, gap, base, top = 64, 18, 190, 30
    width = 60 + len(txns) * (bw + gap)
    height = base + 60
    # A lone bar must not stretch to full width — cap the rendered box.
    maxw = 140 + len(txns) * (bw + gap)
    vcls = {"fraud": "v-fraud", "legitimate": "v-legit", "uncertain": "v-unc"}.get(
        verdict, "v-legit")
    parts = [f"<svg class='tsvg {vcls}' viewBox='0 0 {width} {height}' "
             f"style='max-width:{maxw}px' role='img' "
             f"aria-label='Transaction amount timeline'>"]
    for i, n in enumerate(txns):
        amt = float(n.get("amt") or 0)
        h = max(6.0, (amt / peak) * (base - top))
        x = 60 + i * (bw + gap)
        y = base - h
        cls = "tb-flag" if n.get("flagged") else ("tb-first" if n.get("first") else "tb")
        ts = _short(short_ts(n.get("ts") or n["id"]), 16)
        parts.append(
            f"<g class='{cls}'><title>{_esc(n['id'])} — ${amt:,.2f} · "
            f"{_esc(n.get('ts', ''))} · {_esc(n.get('channel', ''))}</title>"
            f"<rect x='{x}' y='{y:.0f}' width='{bw}' height='{h:.0f}' rx='5'/>"
            f"<text class='t-amt' x='{x + bw / 2:.0f}' y='{y - 8:.0f}'>${amt:,.0f}</text>"
            f"<text class='t-ts' x='{x + bw / 2:.0f}' y='{base + 20}'>{_esc(ts)}</text>"
            "</g>")
    parts.append(f"<line class='t-axis' x1='40' y1='{base}' x2='{width - 10}' y2='{base}'/>")
    parts.append("</svg>")
    day_txt = f" · all on {sorted(dates)[0]}" if same_day and dates else ""
    parts.append(
        f"<p class='gcap'>In-scope exposure builds left (oldest) to right · "
        f"peak ${peak:,.2f} · {len(txns)} transaction{'s' if len(txns) != 1 else ''}{day_txt} · "
        f"hover any bar for amount, timestamp and channel.</p>")
    return "\n".join(parts)
