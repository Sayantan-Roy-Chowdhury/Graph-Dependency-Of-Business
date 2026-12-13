# Progress
Status: **Milestone 0 and Milestone 1 implemented; stopped at the M1 gate for review (2026-12-12).**

## Milestones
- [x] M0 scaffold
- [x] M1 offline vertical slice (awaiting review)
- [ ] M2 persistence and review
- [ ] M3 real reasoning and evaluation
- [ ] M4 UI
- [ ] M5 pilot

## Environment found
- Linux; `python3` is Anaconda Python 3.13.9 (meets 3.11+). Network available for pip.
- Local venv `.venv/` (git-ignored). Resolved pins in `pyproject.toml`; full freeze in `requirements.lock.txt`:
  langgraph 1.3.3, langgraph-checkpoint 4.3.2, langgraph-checkpoint-sqlite 3.2.0 (installed for M2, unused in M1),
  pydantic 2.14.4, networkx 3.7, typer 0.29.3, PyYAML 6.0.4, pytest 9.2.0, ruff 0.17.7.
- Published from the starter workspace; starter-kit prompts, gold evals and developer skills are not included.

## Implementation plan (as executed)
1. M0: `pyproject.toml` (src layout, `changegraph` console script), `.gitignore`, `.env.example`, config with budgets, CLI skeleton.
2. M1: Pydantic domain + proposal schemas → read-only fixture/source loading with path allowlist and exact citation validation → runtime skill registry (frontmatter catalog, safe YAML, name/folder check, size cap, symlink rejection, SHA-256) → NetworkX business graph with per-mode traversal rules → model protocol + budgeted validating client + offline fake → LangGraph `StateGraph` → deterministic planner (SCC cycles, stable topo sort) → Markdown/JSON report → CLI → tests.

## What exists
- `src/changegraph/`: `models.py`, `config.py`, `sources.py`, `skills.py`, `knowledge.py`, `planner.py`,
  `graph.py` (StateGraph + nodes), `models_api/{base,fake}.py`, `service.py`, `reports.py`, `cli.py`.
- Execution graph: `START → intake → load_context → route_skills → discover → retrieve_evidence → assess → expand_frontier → (discover | build_plan | blocked_report)`; `build_plan → (report_draft | build_plan [bounded] | blocked_report) → END`.
- Skill bodies are loaded from `skills/*/SKILL.md` at runtime and rendered into a separate trusted system message; case data goes into an `<untrusted_data>` user message. Impacts carry `origin_skill` + `skill_hash` (set by validation code, not the model).
- Traversal rules (knowledge.py): a resource under new *demand* propagates to other consumers (inverse `uses` → contention) and to its prerequisites (forward `depends_on` → load); contention/load stop unless an `affects` edge exists. Only supported impacts propagate. Visited key `(entity, snapshot revision, mode)`.

## Commands run and results (2026-12-12)
- `python3 -m venv .venv && .venv/bin/pip install -e ".[dev]"` → OK. Clean install also verified in a fresh scratch venv: `changegraph --help` and `import changegraph, langgraph` OK.
- `.venv/bin/changegraph demo --offline --data-dir .changegraph` → status `draft_report`, 7 impacts (2 transitive: dine-in scheduling conflict, shift-lead availability), 3 unknown (insurance, lease, regulatory), 7 questions, 13 ordered actions, 0 cycles, 4 fake model calls.
- `.venv/bin/pytest -q` → **43 passed**.
- `.venv/bin/ruff check src tests` → All checks passed (`ruff format` applied).

## Tests (tests/)
Gate (transitive supported impact, unknowns, exact citations, prerequisite order, over-discovery guard on `takeaway`, determinism, call budget, audit hook proving no `evals/` open and no socket connect); skills (catalog, routing, name mismatch, missing frontmatter, oversize, symlink escape, selected bodies present / unselected absent in adapter input, body edit changes input + hash, removing a domain skill removes its impacts); citations (unknown source, altered excerpt, shifted/invalid offsets, cross-business, path boundaries); validation (unknown entity, unsupplied skill, fabricated citation → unknown and no propagation, dedup + conflicting → disputed, malformed output → one repair then blocked, exhausted budget → partial/blocked); planner (cycles block members+dependents without dropping edges, stable order, bad refs, hash); knowledge traversal; CLI.

## Assumptions and deviations
- **Fake adapter is rule-based keyword matching** tuned to the synthetic fixture style. It reads only the request (skills + context), never files or gold. Its domain rules fire only when the matching skill was supplied. Output is labeled "offline-fake (deterministic rules; not model reasoning)". It proves orchestration, not quality.
- Fixture edges carry `source_ids` only, so profile edges get source-level `EvidenceRef`s without excerpts (status `profile`). Impact claims always require exact excerpts.
- Node order: `expand_frontier` runs **after** `retrieve_evidence`/`assess` (spec lists it first) so only validated, supported impacts propagate. `critique` omitted until M3.
- `change-intake` runs in `intake` before `route_skills`; `route_skills` then records it in the selected set. Question selection is deterministic in M1 (`question-selection` skill not loaded yet).
- M1 compiles the graph without a checkpointer and writes reports to `<data-dir>/cases/<case_id>/report.{json,md}`; SQLite checkpoints/repository are M2.
- `changegraph new` only accepts files under `fixtures/` (allowlist); `evals/` is always refused.
- `regulatory`/`contracts` domain impacts can never be `confirmed` (forced to `unknown`); requests to broker/landlord/authority are drafted actions, never sent.
- Severity labels in the fake are heuristic; no dates are invented (all `due_date` null).

## Known limitations / open issues
- No interrupts, persistence, approval, action status machine or evidence verification yet (M2).
- Question text is templated; plan summaries are generic.
- No injection-specific test yet (sources are delimited as untrusted data; explicit injection scenario is an M3 gate).
- Audit hook in a test is process-wide (harmless: only blocks socket connects).

## Next milestone
M2 — persistent workflow : SqliteSaver checkpoints with stable thread_id, interrupt/resume for questions and approval across processes, plan revision/hash binding, audit events, action state machine and evidence gate.
