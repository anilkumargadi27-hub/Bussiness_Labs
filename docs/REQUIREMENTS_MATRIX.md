# Verification and remaining work

These checks describe observed behavior. They do not predict a hiring score.

| Area | Evidence | Status and limits |
|---|---|---|
| Shared product knowledge | [HTTP handoffs](../tests/test_app.py) and [API examples](API.md) | Verified for inbox and scope with knowledge request IDs |
| Source coverage | [Bulk measurements](../evaluations/results/crawl.json) | 1,559 of 1,560 articles parsed locally. One page returned 404. The public service uses starter content, catalog lookups and incremental batches. |
| Images and refresh | [Ingestion tests](../tests/test_crawl.py), [live status](https://business-labs-ai-consultant.onrender.com/api/knowledge/ingestion/status) | Tested retries on later runs, removal, changed pages, OCR limits and screenshot retrieval. OCR coverage is partial. Continuous multi-day operation still needs observation. |
| Unknown question and expert answer | [Review tests](../tests/test_app.py) | Verified version updates, reuse in drafts and separation between workspaces |
| Typed inbox | [Rules](../task2-inbox-agent/logic.ts), [transactions](../task2-inbox-agent/server.ts) | Draft, edit, replace, reject, escalate, history, streak and optional simulated delivery. Real outbound mail is disabled. |
| Human learning | [Feedback experiment](../evaluations/results/feedback.json) | Demonstrated a reversible brevity rule using simulated edits. Real human judgments are pending. |
| Meeting analysis | [Stages and estimates](../task3-meeting-to-scope/agents.py), [approvals](../task3-meeting-to-scope/scopes.py) | Tested long input, questions, evidence checks, hours, revision conflicts, extra work and draft PDF. Estimates need engineer validation. |
| Interface | [Browser suite](../tests/browser.py), [captures](screenshots) | Tested public navigation, chat, draft editing, changes and PDF export. Layout checked at four widths. |
| Model evidence | [Offline results](../EVALS.md), [paid trial runner](../evaluations/live.py) | 68 offline cases and [two local classification baselines](../evaluations/results/local_models.json). Live Claude, vision interpretation and two-model quality, cost and speed comparisons need credentials and budget. |
| Operations | [Deployment](DEPLOYMENT.md), [Actions](https://github.com/anilkumargadi27-hub/Bussiness_Labs/actions) | One-command Docker startup, CI and automatic deployment verified. Same-browser [recovery](../tests/test_recovery.py) protects small workspaces on an empty SQLite server. Global search state can reset. |
| Writing | [Overview](../README.md), [design](../DESIGN.md), [evaluation](../EVALS.md), [AI log](../AI_LOG.md) | Candidate review and original interaction history still required. History reflects actual commit times. |
| Candidate work | [Email format](API.md), [example scenarios](../datasets/meetings.json) | Samples are synthetic. Supply 50 original emails, three recorded role-plays including a follow-up, personal review decisions and the first 30 seconds on camera. |
