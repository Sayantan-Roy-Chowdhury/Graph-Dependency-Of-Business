# Milestones and acceptance gates

## 0 — Scaffold
Create package, venv instructions, pinned/resolved dependency set, CLI skeleton, config, gitignore, docs/PROGRESS.md; no secrets or live calls. Gate: clean local install if network available, import and CLI help work, test and lint commands run. Record blockers if environment prevents installs.

## 1 — Offline vertical slice
Implement typed models, source ingestion and exact citations, runtime skill registry, fake model, business graph, real LangGraph analysis flow through draft plan, deterministic traversal, planner and reports. Use catering fixture. Gate: demo output contains at least one supported transitive impact, one explicit unknown, evidence references and ordered prerequisites. Test malformed IDs, invalid citations, cycles, dedup and skill body loading. Verify runtime never opens gold file. No UI or real model.

## 2 — Persistent workflow
SQLite checkpoint and repository; question/approval interrupt/resume, CLI lifecycle, revision hash, action status machine, evidence gate, audit and reopening. Gate: process exits during question; fresh process resumes same thread; plan can be approved/rejected, stale approvals denied; duplicate retries do not duplicate events; missing/invalid evidence cannot verify; blocked prerequisites and downstream reopening tested. No external action tools.

## 3 — Genuine agentic discovery
Optional provider adapter; structured hypotheses, independent critique, evidence retrieval, dynamic skill routing and bounded iterative discovery. Build evaluation harness with baseline single prompt and no-domain-skills ablation. Gate: offline regression plus recorded comparison methodology and, only with opted-in credentials/budget, real-model runs; tests verify prompt injection ignored, conflicts retained, loops stop, model/schema errors yield partial or blocked results. Do not report synthetic fake as LLM performance.

## 4 — UI
Local Streamlit interface for intake, graph, evidence, questions, approval, action ledger, export. Reuse service; do not replicate state machine. Gate: complete demo from UI; refresh/restart preserves case, no accidental approval; report sources and unknowns visible. Localhost only by default.

## 5 — Pilot (requires separate consent)
Interview 5–10 business owners; choose a specific recurring change from evidence. Consider read-only official-source adapter (Ontario/municipal sources with dates and links), redacted business documents, user consent, privacy and retention, access isolation, threat model. Validate with domain experts. External execution, multi-tenant production and integrations are out of scope until authorized and designed. No automatic deployment.
