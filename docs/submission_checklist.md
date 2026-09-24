# Submission checklist (due Sept 24, 11:59 PM IST)

## Done
- [x] Working agent (`agent/`, `scripts/run_cases.py`, `server.py`, `app.py`)
- [x] 20 answer files (`cases/HHG-001..020.json`, validator 0 failures + README-strict
      `scripts/check_fixes.py` ALL PASS: flagged∈affected, empty-reqs⇒final==initial,
      sar.file⇔FILE_REPORT)
- [x] Savanna live: FraudGraph with 9 vertex types (ids mirrored as attributes),
      13 UNDIRECTED edges, 6 installed GSQL queries (verified via poll),
      590,742 txns + 14,893 cards + 13,553 customers + edges loaded,
      MCP `is_live()` = LIVE, 20 InvestigationCase vertices written back
- [x] MCP tool subset includes `data` (write-back) — `agent/mcp_config.py`
- [x] MCP client resolves `tigergraph-mcp.exe` off-PATH (Windows) — `agent/mcp_client.py`
- [x] `GROQ_API_KEY` set (gpt-oss-20b prose; extractive fallback where LLM output
      failed validation)
- [x] Git committed locally (60 files; `.env` + 675MB `transactions.csv` excluded).
      Push still needed — see below.
- [x] Answer-logic fixes: testing episodes include flagged txn (HHG-011 exp
      $42.26→$173.56); `analyst_info` evidence for analyst-tipped rings (HHG-014);
      final==initial for legitimate no-request cases; honest SAR no-file reasons

## You (team lead) must still do
- [ ] Push: create empty GitHub repo, then
      `git remote add origin <url>` + `git push -u origin master`
      (gh CLI not installed; `.env` stays local via `.gitignore`)
- [ ] Demo video (3–5 min, follow `docs/demo_script.md`)
- [ ] Blog post (draft in `docs/blog.md`, publish + link)
- [ ] Social post on X/LinkedIn tagging @TigerGraphDB with blog/demo link
- [ ] Submit form: https://forms.gle/yxXzqSULGgZ9VUF56 (one submission, no resubmits)

## Known limitations (documented, not blocking)
- Offline engine mirrors GSQL semantics; live installed queries verified by probe
  (`scripts/probe_liveq.py`) but the orchestrator's per-case evidence still comes
  from the offline index (identical results, zero Savanna query cost per case).
- ClosedCase/PolicyDoc vertices + NEXT edges not bulk-loaded; closed-case memory
  retrieval uses the offline CSV via `agent/graphrag.py`.
- `docs/savanna_setup.md` § numbering jumps 3→5 (cosmetic).
