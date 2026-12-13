# Architecture contract

## Proposed source layout
```
src/changegraph/
  cli.py             # commands, no domain logic
  models.py          # typed domain entities and enums
  config.py          # env + budgets
  graph.py           # StateGraph construction and routing
  nodes/             # narrowly scoped execution nodes
  skills.py          # metadata discovery, selected body loading, hashes
  models_api/        # protocol, offline fake, optional real model adapter
  tools/             # allowlisted read-only source search and retrieval
  knowledge.py       # typed directed graph + validation/traversal
  planner.py         # deterministic ordering, cycle and dependency checks
  verification.py    # explicit evidence gate
  repository.py      # SQLite domain data + audit
  service.py         # lifecycle, resume and authorization guards
  reports.py         # Markdown/JSON rendering
```
Use `pyproject.toml`, `.env.example`, `.gitignore`, `tests/` and `docs/PROGRESS.md`. Choose a consistent local data folder excluded from Git. This is a suggested module layout, not a demand for empty files.

## Domain contracts
Use stable IDs, ISO dates and JSON-safe enums. Pydantic models validate at boundaries; state may be TypedDict with validated JSON payloads. All records have business_id/case_id where appropriate; prevent cross-business lookups.
- BusinessSnapshot: id, business_id, revision, jurisdiction, sector, entities, edges, source_ids, unknown_fields.
- Entity: id, kind, label, attributes, evidence_refs. Kinds include change, service, process, resource, person/role, contract, system, obligation, location.
- BusinessEdge: id, src, dst, kind, evidence_refs, status. `affects` is causal candidate direction; `depends_on` is dependent -> prerequisite; `uses` is consumer -> resource. Define per-kind traversal rules; not all relationships imply downstream impact. Inverse traversal of `depends_on` and `uses` may identify affected dependents; do not treat graph adjacency as proof.
- ChangeRequest: id, business_id, snapshot_revision, narrative, proposed_date, structured delta, constraints.
- Source: id, origin, title, captured_at, effective_date (nullable), authority category, synthetic flag, sha256, text or local reference. Untrusted data. EvidenceRef: source_id, exact excerpt, locator (line range or character offsets), claim scope. Check exact text and location deterministically, but entailment requires separate judgment; citation presence does not establish truth.
- Impact: id, domain, summary, path (edge IDs), status confirmed/conditional/unknown/disputed, evidence_refs, assumption, missing_info, severity, rationale, origin_skill, skill_hash. Confirmed means supported within scope, not legal approval. Record competing evidence; never treat synthetic fixtures as real-world authority.
- Question: id, text, why, linked impact IDs, expected response type. Answer: question_id, value, provided_by, timestamp, source reference.
- Action: id, impact_ids, title, responsible_role, prerequisite_ids, status proposed/approved/in_progress/blocked/evidence_submitted/verified/rejected/reopened, due_date nullable, verification_criteria, required_evidence_type, evidence_refs. Action DAG uses prerequisite -> dependent; normalize separate from business graph. An approval is not verification.
- Plan: revision, snapshot_revision, ordered action IDs, blocking cycles, content hash (canonical substantive JSON), unresolved items. Approval binds to case_id, revision and hash. Changed substantive content invalidates approval.
- AuditEvent: id, case_id, event_type, actor, timestamp, revision, entity_ids, redacted summary, idempotency_key. Append-only API; local SQLite is not tamper-proof.

## Execution graph
```
START -> intake -> load_context -> route_skills -> discover
  -> expand_frontier -> retrieve_evidence -> assess -> critique
  -> route_next:
      more evidence/frontier & budget -> discover or retrieve_evidence
      missing answer & budget -> ask_owner (interrupt) -> reassess -> discover
      otherwise -> build_plan -> validate_plan
      invalid repairable plan & budget -> build_plan
      invalid nonrepairable -> blocked_report -> END
      valid -> report_draft -> review_plan (interrupt in M2)
         approve -> persist_approved -> END
         reject/edit -> revise (bounded) or rejected_report -> END
```
Milestone 1 can end after draft report (questions are emitted, not interactive). M2 adds real interrupts, resume and a separate stateful action-verification graph/service. Never use model routing directly without validation. M3 adds independent critique. Repeated approval rejection consumes revision budget; no silent approval. If budget is exhausted, report partial status and unresolved frontier rather than inventing certainty.

Verification workflow: submit evidence -> validate source and action criteria -> assess adequacy -> human review if ambiguous -> verified or blocked/reopened -> audit and dependency recalculation. Block dependent readiness until prerequisites verified; if prerequisite reopens, reopen affected downstream verified actions for review, and clear readiness for others.

## State and checkpointing
Persist case_id, snapshot revision, change, current candidates, frontier/visited keys, evidence IDs, questions/answers, selected skill IDs/hashes, plan, counters, pending review, errors and audit references. Raw data instead of formatted prompts. One active analysis thread per case revision; stable thread_id stored in repository. `interrupt` payload JSON-serializable; resume via `Command(resume=...)` and same config. Node restarts on resume; separate side effects, use idempotency keys/unique constraints and transactions. Use durable local SQLite checkpointer package, not in-memory saver outside unit tests. Test restart using new process. Reconcile DB/checkpoint divergence conservatively; never duplicate events or infer approvals from missing state.

## Runtime skill system
Read trusted local `skills/*/SKILL.md` only (reject path traversal/symlinks outside root). Parse YAML safely; validate name matches folder, description and metadata; enforce size cap. Catalog descriptions, deterministic initial domain routing with optional bounded model proposal constrained to registry IDs. Always load core impact-discovery, evidence-assessment and action-planning skills at relevant nodes. Load domain bodies on demand; pass actual content into separate trusted instruction messages with input evidence distinctly delimited. Log selected IDs and SHA-256 hashes. Tests show body changes alter adapter input and unselected bodies are absent. No execution of scripts from skills, no untrusted skill modification, no automatic promotion. Developer skills under `.claude/skills/` are different and never loaded by runtime.

## Model and tool boundary
Protocol `generate(task, trusted_skill_texts, structured_context, output_schema) -> validated result`. Fake returns deterministic proposals using synthetic facts (must not read eval labels); clearly label fake output. Real adapter optional via env, provider structured outputs with schema validation, one repair retry, no provider/model assumptions hardcoded. Read-only local source search/get, optional live retrieval later behind allowlists. Model never writes DB or runs arbitrary tools; validated functions do. Sanitize excerpts/logs and avoid secrets. No live model with private records unless consent/config explicitly allow it.

## Graph algorithm
Seed changed entities from structured delta; route relevant domain skills, propose impacts and evidence-linked edges including unknowns. Traverse typed relations via a visited `(entity_id, change_revision, direction)` key, maintain bounded frontier, dedup normalized impact IDs. LLM may hypothesize missing edges; validate referential integrity and label unverified links. Follow transitive paths with recorded reasons, not indiscriminate graph reachability. Distinguish business cycles (possible) from action cycles (blocking). SCC detection + stable topological sort for acyclic actionable components; do not silently break cycles. Prioritize critical blockers, then dependencies, then estimated deadlines (unknown stays unknown).

## Budgets (configurable starting defaults)
Max 3 discovery rounds, depth 4, 50 impacts, 8 owner questions per case, 2 plan revisions, 12 LLM calls total per analysis (offline fake calls separately counted), 1 schema repair per call within total, bounded source excerpts and request timeout. Report truncation and unresolved nodes. Cap graph recursion as defense-in-depth. Deterministic nodes do not consume LLM budget. No retries for denied actions; only bounded transient retries.

## CLI contract (proposed)
`changegraph demo --offline --data-dir .changegraph`;
`changegraph new --profile fixtures/catering/business.json --change fixtures/catering/change.json --sources fixtures/catering/sources.json --offline`;
`changegraph show CASE_ID`; `changegraph resume CASE_ID --answer-file answers.json`; `changegraph approve CASE_ID --revision N --hash HASH`; `changegraph reject CASE_ID --reason TEXT`; `changegraph evidence CASE_ID ACTION_ID --file evidence.json`; `changegraph export CASE_ID --format markdown`.
Commands not implemented until milestone; README must reflect actual syntax. Approval and verification paths must call same service validation whether CLI or UI.
