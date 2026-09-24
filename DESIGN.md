# Design

## Theme

Light, calm analyst workbench wearing the Hacker House Goa identity. Physical scene: a fraud analyst mid-shift in a bright operations room triaging cases for hours, and the same screen projected to judges during the demo. The sentence forces a light theme with high-contrast text and identity concentrated in the header and verdict system, not a dark terminal aesthetic.

Color strategy: **Restrained** — tinted near-white working surface, one deep-green header band, signal yellow reserved for primary actions and selection states.

## Color

All tokens in OKLCH.

| Token | Value | Role |
|---|---|---|
| `--paper` | `oklch(0.985 0.006 160)` | App background, faint green-tinted near-white |
| `--surface` | `oklch(1 0 0)` | Cards, expanders, sidebar panels |
| `--ink` | `oklch(0.24 0.02 160)` | Body text (≥12:1 on paper) |
| `--muted` | `oklch(0.44 0.025 160)` | Secondary text (~7:1 on paper, passes 4.5:1) |
| `--line` | `oklch(0.88 0.015 160)` | 1px borders, dividers |
| `--brand` | `oklch(0.45 0.105 158)` | Header band, legitimate verdict, links (≈ `#0B6839`) |
| `--signal` | `oklch(0.93 0.20 105)` | Primary buttons, selected states (≈ `#FEE101`), always paired with `--brand` text |
| `--fraud` | `oklch(0.52 0.19 28)` | Fraud text/symbols on `--fraud-bg` |
| `--fraud-bg` | `oklch(0.95 0.035 28)` | Fraud banner tint |
| `--ok-bg` | `oklch(0.94 0.05 158)` | Legitimate banner tint |
| `--warn` | `oklch(0.55 0.13 80)` | Uncertain text/symbols on `--warn-bg` |
| `--warn-bg` | `oklch(0.955 0.045 85)` | Uncertain banner tint |
| `--route-l2` | `oklch(0.45 0.16 28)` | L2 action chip fill (white text) |

Every status is redundantly encoded: uppercase label + geometric symbol + position. Never color-alone. No gradients, no glass, no shadows above 8px blur (in practice: borders only, no shadows).

## Theme behavior

No forced theme. The app follows the OS `prefers-color-scheme` automatically —
this is the fix for the earlier dark-mode breakage, which was caused by a
hardcoded-light `.streamlit/config.toml` fighting Streamlit's theme toggle
(the file is deleted; Streamlit 1.64 renders tabs/controls via react-aria, so
brand-active states are re-asserted in CSS against the real DOM). All custom
CSS runs off variables with a dark override:

| Token | Light | Dark |
|---|---|---|
| `--paper` | `oklch(0.985 0.006 160)` | `oklch(0.27 0.02 160)` |
| `--surface` | `oklch(1 0 0)` | `oklch(0.33 0.025 160)` |
| `--ink` | `oklch(0.24 0.02 160)` | `oklch(0.93 0.012 160)` |
| `--muted` | `oklch(0.44 0.025 160)` (~7:1) | `oklch(0.74 0.02 160)` (~7:1) |
| `--line` | `oklch(0.88 0.015 160)` | `oklch(0.44 0.02 160)` |
| `--brand` | `oklch(0.45 0.105 158)` | `oklch(0.78 0.13 160)` |
| `--fraud` / bg | `0.52 0.19 28` / `0.95 0.035 28` | `0.78 0.14 28` / `0.33 0.06 28` |
| `--warn` / bg | `0.55 0.13 80` / `0.955 0.045 85` | `0.80 0.13 82` / `0.34 0.06 82` |

The masthead band stays deep green in both modes. The queue table's probability
bars intentionally keep Streamlit's risk-red: it encodes fraud-risk intensity
next to exact numbers, not brand identity.

## Typography

- UI sans (body, data, headings, buttons): system stack `-apple-system, "Segoe UI", Inter, Roboto, sans-serif`. One family carries the product.
- Mono microcopy (kickers, labels, tags, refs): `"Victor Mono", ui-monospace, monospace`, uppercase, letter-spacing `0.04em`. Echoes hhgoa.com's Victor Mono voice.
- Display (masthead wordmark only): `Imbue, Georgia, serif`, weight 600, letter-spacing `-0.02em`, max size `2.5rem`. Matches hhgoa.com's condensed display; never used in labels, buttons, or data.
- Scale ratio ~1.2, fixed rem sizes. Body prose capped at `75ch`. Headings use `text-wrap: balance`.

## Layout

- Green masthead band (full-bleed tint block, white + signal text) with wordmark, session meta, verdict tally.
- Sidebar as case queue: second neutral layer (`--surface` on `--paper`), mono kicker, native select + refresh.
- Verdict banner: full 1px border + tinted background + symbol + label. No side-stripe accents anywhere.
- Stat strip: single ruled row with dividers, mono labels over sans values. No hero-metric gradient cards.
- Timeline: numbered sequence (trigger → evidence → verify → act → record) — numbers earn their place as a real ordered flow.
- Tabs for Evidence / Next-best action / SAR / Graph memory (native Streamlit affordance, styled).
- Spacing rhythm alternates dense (stat strip, tables) and open (summary, narrative). `flex-wrap` rows, no breakpoint grids needed at this density.

## Components

- Investigation graph (`graph_view.render_case_graph`): layered CASE → CARD →
  TXNs → shared origin + dashed prior-case edges, pure SVG from the memorized
  `graph_snapshot` (zero dependencies, no data access at render). Two-line
  nodes (id + detail); the attack path (case → subject card → flagged/first
  txns) renders hot — fraud red on fraud verdicts, brand green otherwise —
  with an `attack path` legend swatch. Node and edge `<title>` tooltips carry
  full detail; node hover thickens the ring.
- Exposure timeline (`graph_view.render_txn_timeline`): amount bars oldest →
  newest, flagged/first highlighted; x-labels collapse to HH:MM when all bars
  share a day (full date moves to the caption).
- Decision journey: three-stage Assess (p₀) → Verify (GATE/SKIP) → Decide
  (p final) strip plus the R1–R10/3a policy strip — cited policies light up
  with hover tooltips naming the actions; only cited policies activate.
- Queue triage: verdict filter + dataframe with p₀, p-final progress, exposure,
  policy count, graph size; single-row select opens the case via session state.
- Chips (source, route, status): uppercase mono, 1px border, 999px radius pills. Route L2 filled `--route-l2` with white text; L1 amber-tinted border; AUTO green outline.
- Probability scale: custom bar with stop-band markers at 0.15 / 0.85 and a marker at p. Text states the band.
- Evidence rows: native expanders titled `[SOURCE] claim…`; body holds claim, ref in code block, entity caption.
- Buttons: signal-yellow fill + brand text for primary; default Streamlit secondary otherwise. Same shape everywhere.
- Empty state teaches (`run_cases.py` hint); loading uses Streamlit's native skeletons where applicable.

## Motion

No entrance or scroll choreography (product ban). Hover/focus transitions 150–200ms ease-out. `@media (prefers-reduced-motion: reduce)` disables all transitions.

## Accessibility

WCAG 2.2 AA. Muted text ≥ 4.5:1. Symbols + text for every state. Native controls preserve keyboard operability. Content never gated on animation classes. Global `:focus-visible` brand outline. Sidebar carries a queue distribution bar (redundant with masthead counts, never color-alone). Detail grid stacks single-column under 640px; verified zero horizontal overflow at 390px.
