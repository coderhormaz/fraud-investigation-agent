# Product

## Register

product

## Users

Fraud analysts triaging card-fraud cases (verdict, probability, evidence, next-best-action) and hackathon judges/demo viewers evaluating the work. Both matter equally: the dashboard must support fast, accurate analyst workflow in long sessions and read as polished, credible demo material.

## Product Purpose

Agentic fraud investigation (TigerGraph + GraphRAG + policy-gated actions) over the IEEE-CIS dataset (590k txns, 20 exam cases HHG-001..020). The dashboard is the analyst surface on trigger → evidence → policy-gated next-best-action with case memory. Success: an analyst reaches a defensible verdict and next action in minutes, and a judge grasps the pipeline's value in one screen.

## Brand Personality

hhgoa-inspired, toned down. Professional, dense, functional; credible investigation tool wearing the Hacker House Goa identity (deep green, signal yellow, mono labels, condensed display) without hype styling. No playful illustration, no emoji — symbols and typography carry meaning.

## Anti-references

- Playful/hype styling transplanted from the marketing site (oversized display type, poster energy, decorative illustration).
- Emoji as semantic indicators (verdict dots, route icons, source icons). Use text labels, geometric symbols, and type weight instead.
- Generic Streamlit default chrome (unstyled headers, rainbow emoji badges, uniform cards).
- SaaS hero-metric clichés and identical icon-card grids.

## Design Principles

1. Verdict first, evidence on demand: the top of the screen answers fraud/legitimate/uncertain, probability, and exposure; everything else is progressive disclosure.
2. Borrow brand, respect sessions: hhgoa green/yellow/mono signal identity in the header and verdict system, while the working surface stays calm, high-contrast, and scannable for long triage.
3. Never color-alone: every status, verdict, and route is redundantly encoded (label + symbol + position), meeting WCAG contrast on all body text.
4. Dense but rhythmic: vary spacing and use tables/timeline structures over card stacks; no nested cards.
5. Deterministic honesty: policy, evidence provenance, and stop reasons are always visible; the UI never implies LLM certainty where the engine decided.

## Accessibility & Inclusion

WCAG 2.2 AA target. Body text ≥ 4.5:1; verdict/route never color-alone (symbol + uppercase label). Full keyboard operability for case selection and tabs/expanders (native Streamlit controls). Reduced-motion support: no entrance-gated reveals; any animation degrades to instant.
