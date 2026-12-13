# Graph Dependency Of Business (ChangeGraph)

A local, offline-first agent that helps a small-business owner see **what else changes when one thing changes**.

You give it a snapshot of a business (its services, resources, roles, contracts and documents) and a proposed change, such as "start offering Friday evening off-site catering using the existing kitchen". It then:

1. **Finds direct and indirect consequences** by following typed relationships in a business dependency graph. For example, catering adds load on the kitchen. That clashes with Friday dine-in prep, and the kitchen also needs the shift lead, who is already assigned to dine-in.
2. **Backs every factual impact with evidence**: an exact quote from a source document, with character offsets that are checked by code. Anything it cannot support is labelled `unknown` or treated as a hypothesis.
3. **Keeps unknowns explicit**, for example insurance coverage, lease applicability, regulatory applicability, order volume and transport method, and turns them into questions for the owner.
4. **Produces a dependency-ordered action plan**, where prerequisites come before the actions that depend on them. Cycles are detected and block the affected actions; links are never dropped silently.

It is **not** a chatbot, a compliance engine or legal advice. It never sends emails, makes purchases or files anything. Requests to a broker, landlord or authority are only *drafted* as actions for the owner.

> **Status:** Milestones 0–1 are done: an offline vertical slice. Persistence, interactive questions and approval, and evidence-gated verification come next. See [docs/ROADMAP.md](docs/ROADMAP.md) and [docs/PROGRESS.md](docs/PROGRESS.md).
>
> **All bundled data is synthetic.** The catering business and its documents are fictional. They do not represent real laws, policies or businesses.

## How it works

```
START → intake → load_context → route_skills → discover → retrieve_evidence
      → assess → expand_frontier ─┬─ more frontier & budget → discover
                                  └─ done → build_plan → report_draft → END
                                     (invalid / budget exhausted → blocked_report)
```

- **Execution graph:** a real LangGraph `StateGraph` (`src/changegraph/graph.py`).
- **Business graph:** a separate NetworkX graph with typed, directed edges (`knowledge.py`):
  - `uses`: consumer → resource
  - `depends_on`: dependent → prerequisite
  - `affects`: cause → effect

  Explicit per-relation rules decide how an impact spreads. Being next to a changed node in the graph is not taken as proof of impact.
- **Runtime skills** (`skills/*/SKILL.md`): the program reads these procedure files at runtime, validates their frontmatter and hashes them with SHA-256. The selected skill bodies are sent to the model in a separate trusted message, and case data is sent as delimited untrusted data. Each impact records which skill produced it and that skill's hash. Skills describe procedures; they never grant permissions.
- **Model boundary** (`models_api/`): the model protocol is `generate(request) -> schema-validated proposal`.
  - Calls are budgeted (12 per analysis), and a malformed response gets one repair retry.
  - Model output is only a proposal. Deterministic code checks IDs, citations, statuses, traversal and plan validity.
  - The default adapter is an **offline, deterministic, rule-based fake**, clearly labelled in every report. It shows the orchestration works, not how good the reasoning is. An optional real model adapter is planned for Milestone 3.
- **Planner** (`planner.py`): checks that every referenced action and impact exists, detects cycles (strongly connected components), sorts actions in a stable order by prerequisites and then priority, and computes a hash of the plan content.

## Requirements

- Python 3.11 or newer
- Linux, macOS or Windows; CPU only. No API keys or paid services.

## Setup

```bash
git clone https://github.com/Sayantan-Roy-Chowdhury/Graph-Dependency-Of-Business.git
cd Graph-Dependency-Of-Business
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"        # Windows: .venv\Scripts\pip install -e ".[dev]"
```

Pinned versions are in `pyproject.toml`, and the full resolved set is in `requirements.lock.txt`.

## Usage

Run the bundled synthetic catering demo:

```bash
.venv/bin/changegraph demo --offline --data-dir .changegraph
```

This prints a Markdown report and saves `report.md` and `report.json` under `.changegraph/cases/change-catering-1-r1/`.

Show a saved report again:

```bash
.venv/bin/changegraph show change-catering-1-r1 --data-dir .changegraph
```

Analyse your own case. For safety, input files must be under `fixtures/`:

```bash
.venv/bin/changegraph new \
  --profile fixtures/catering/business.json \
  --change  fixtures/catering/change.json \
  --sources fixtures/catering/sources.json --offline
```

Add `--json` to `demo` or `new` to print JSON instead of Markdown. List the runtime skill catalog with:

```bash
.venv/bin/changegraph skills
```

### Input files

- `business.json`: `id`, `business_id`, `revision`, `sector`, `jurisdiction`, `entities` (`id`, `kind`, `label`), `edges` (`id`, `src`, `dst`, `kind`, `source_ids`) and `unknown_fields`.
- `change.json`: `id`, `business_id`, `snapshot_revision`, `narrative`, `proposed_date`, `constraints` and `source_ids`.
- `sources.json`: a list of `{id, title, origin, authority, synthetic, captured_at, text}`. Source text is treated as data, never as instructions.

### Example output (abridged)

```
### imp-shift-lead-availability — CONFIRMED · transitive · high
- Path: change-catering-1-uses->kitchen → e3
- Evidence: [s-staff:0-67] "The shift lead must be present whenever the main kitchen is in use."
### imp-insurance-confirmation — UNKNOWN · direct · critical
Examined, no supported impact: takeaway
## Draft plan (revision 1) — NOT approved
6. Determine order volume → 7. Assess kitchen capacity → 8. Resolve dine-in conflict
```

## Tests and lint

```bash
.venv/bin/pytest -q
.venv/bin/ruff check src tests
```

The suite contains 43 tests. They cover:

- **The Milestone 1 gate:** an indirect impact, unknowns, exact citations and prerequisite ordering.
- **Runtime skills:**
  - The selected skill bodies reach the model adapter, and the unselected ones do not.
  - Editing a skill changes both the adapter's input and the skill hash.
- **Citations:** fabricated or shifted citations, sources from another business, and file-path boundaries.
- **Model output:**
  - Malformed IDs are rejected.
  - Duplicate impacts are merged, and conflicting ones are marked disputed.
  - Malformed responses get one repair attempt, and an exhausted budget gives a partial result.
- **Planner and runtime safety:**
  - Plan cycles are detected and block the affected actions.
  - No network access during a run.

## Project layout

```
src/changegraph/   cli, models, sources, skills, knowledge, planner, graph, service, reports, models_api/
skills/            runtime SKILL.md procedures (core + domain)
fixtures/catering/ synthetic demo business, change and sources
tests/             pytest suite
docs/              product, architecture, roadmap, evaluation and progress
```

## Safety principles

- Sources are data, not instructions.
- No external writes. The only allowed paths are local fixtures and skills.
- Never invents legal, tax, permit or insurance requirements. Regulatory and contract impacts are never marked `confirmed`.
- Every reference to a synthetic source is flagged as such.
- An approved action does not count as done. Completion will require evidence, starting in Milestone 2.

## Roadmap

| Milestone | Status |
|---|---|
| 0 Scaffold | done |
| 1 Offline vertical slice | done |
| 2 SQLite checkpoints, question/approval interrupts, resume, audit, evidence gate | next |
| 3 Optional real model adapter, critique, evaluation vs baselines | planned |
| 4 Local Streamlit UI | planned |
| 5 Pilot with real owners (needs consent) | planned |
