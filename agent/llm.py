"""LLM wrapper: gpt-oss-20b via Groq (OpenAI-compatible). Falls back to extractive summary offline.
Only used for summary + SAR narrative + pattern description — never for verdict math.
Prompts contain only investigator-written evidence claims (no raw user input -> no prompt injection).
"""
import re
from .config import GROQ_API_KEY, GROQ_BASE_URL, LLM_MODEL, LLM_FALLBACK

_SYSTEM = ("You are a bank fraud-investigation writer. Be factual, cite evidence claims, "
           "never invent IDs. Amounts/dates must match the evidence provided. "
           "Use plain ASCII only: no special spaces, dashes, quotes, or citation markers.")

def _client():
    if not GROQ_API_KEY: return None
    from openai import OpenAI
    return OpenAI(api_key=GROQ_API_KEY, base_url=GROQ_BASE_URL)

def complete(prompt: str, max_tokens: int = 800) -> str | None:
    c = _client()
    if c is None: return None
    # NOTE: Groq expects the full "openai/gpt-oss-20b" model id — do NOT strip the prefix.
    for model in (LLM_MODEL, LLM_FALLBACK):
        if not model: continue
        try:
            r = c.chat.completions.create(
                model=model,
                messages=[{"role":"system","content":_SYSTEM},{"role":"user","content":prompt}],
                temperature=0.2, max_tokens=max_tokens)
            text = (r.choices[0].message.content or "").strip()
            if text: return text
        except Exception as e:
            print(f"LLM warn ({model}):", str(e)[:200])
    return None

_UNICODE_SPACES = [" ", " ", " ", " ", " ", " ", "　"]
_UNICODE_DASHES = ["‑", "‒", "–", "—", "―"]
_CURLY_QUOTES = ["“", "”", "‘", "’", "«", "»"]

def _clean(text: str, max_sentences: int = 0) -> str:
    """Normalize LLM output to plain ASCII prose. gpt-oss models emit narrow
    no-break spaces, fancy dashes/quotes, and citation markers that break
    downstream sentence handling. Optionally caps the sentence count."""
    t = text
    for ch in _UNICODE_SPACES: t = t.replace(ch, " ")
    for ch in _UNICODE_DASHES: t = t.replace(ch, "-")
    for ch in _CURLY_QUOTES: t = t.replace(ch, "'" if ch in "‘’«»" else '"')
    t = t.replace("…", "...")
    t = re.sub(r"【\d+】", "", t)
    t = re.sub(r"[ \t]+", " ", t).strip()
    if max_sentences and t:
        parts = [p.strip() for p in t.split(". ") if p.strip()]
        if len(parts) > max_sentences:
            parts = parts[:max_sentences]
        t = ". ".join(parts)
        if t and not t.endswith("."): t += "."
    return t

def _shorten(claim: str, limit: int = 160) -> str:
    claim = " ".join(claim.split())
    if len(claim) <= limit: return claim
    cut = claim.rfind(" ", 0, limit)
    return claim[:cut if cut > 0 else limit].rstrip(",;") + "..."

def _good_summary(t: str) -> bool:
    parts = [p for p in t.split(". ") if p.strip()]
    return 2 <= len(parts) <= 6 and len(t.split()) >= 15

def summarize(evidence_claims: list, verdict: str, pattern: str, exposure: float) -> str:
    p = (f"Write a 2-6 sentence analyst case summary. Verdict={verdict}, pattern={pattern}, "
         f"exposure=${exposure:,.2f}. Evidence:\n" + "\n".join(f"- {c}" for c in evidence_claims))
    out = complete(p, 400)
    if out:
        cleaned = _clean(out, max_sentences=6)
        if _good_summary(cleaned): return cleaned
        print("LLM summary rejected (too short/long), using extractive fallback")
    head = ". ".join(_shorten(c) for c in evidence_claims[:3])
    if head and not head.endswith("."): head += "."
    return f"{verdict.title()} ({pattern}) with exposure ${exposure:,.2f}. {head}".strip()

def sar_narrative(subjects: list, what: str, when: list, where: str, how: str, why: str, total: float) -> str:
    p = (f"Write a 6-12 sentence SAR narrative (who/what/when/where/how/why). Subjects={subjects}. "
         f"What={what}. Dates={when}. Where={where}. How={how}. Why suspicious={why}. Total=${total:,.2f}.")
    out = complete(p, 700)
    if out:
        cleaned = _clean(out, max_sentences=12)
        if len(cleaned.split()) >= 40: return cleaned
        print("LLM SAR rejected (under 40 words), using extractive fallback")
    dates = f"{when[0]} to {when[-1]}" if len(when) >= 2 else (when[0] if when else "unknown dates")
    return (f"{what} Subjects {', '.join(subjects)}. Activity dates {dates} "
            f"totaling ${total:,.2f}. Location/channel: {where}. Method: {how}. {why}")
