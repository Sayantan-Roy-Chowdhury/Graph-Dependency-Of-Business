# Product specification

## Target
Owner-operated businesses (initially Ontario independent food-service businesses) lack a dedicated operations/compliance team. A decision such as catering, changing suppliers, moving premises or extending opening hours may affect many disconnected processes. The owner needs a grounded, actionable map and a way to know what remains unresolved.

## Product hypothesis
A stateful agent that discovers non-obvious dependencies, asks targeted questions, coordinates evidence-gathering and tracks verified resolution is more useful than a one-shot checklist. This is a differentiation hypothesis, not a claim of absolute novelty or validated demand.

## User journey
1. Create business profile: industry, jurisdiction, location scope, offerings, roles, systems, suppliers, documents and known constraints. Upload synthetic text/JSON for MVP. Unknown fields remain unknown.
2. Describe change with desired date, scope and constraints. Compare with baseline; do not mutate baseline.
3. Discover impact candidates across domains; traverse known business edges; propose additional relationships with provenance. Label confirmed, conditional, disputed or unknown. Ask the few questions most likely to change the plan.
4. Produce impact graph with rationale and path from the initiating change, source excerpts, missing information and confidence category. Show alternatives and blockers.
5. Produce action DAG (prerequisite before dependent), owner/role, risk, relative deadline or unknown, acceptance criteria and evidence requirements. Cycles block affected actions; do not silently drop edges.
6. Owner approves/rejects a specific plan revision. No external execution in MVP. User manually performs tasks and records evidence; agent verifies only supported completion, escalates ambiguous items and reopens actions when relevant evidence changes.
7. Report completed, blocked, unresolved and changed items with audit history. Committing a revised baseline is explicit and separately authorized (later milestone).

## Scope
Initial scenario: restaurant considering off-site catering. Other evaluation changes: supplier substitution, relocation, extended hours, equipment replacement, new delivery channel. Domain-specific rules live in skill files, not graph topology. MVP not a live compliance engine, accounting system, CRM, general-purpose autonomous employee or regulator. No invented official approvals.

## Deliverables and measures
Structured JSON and readable Markdown impact report; graph visualization in later milestone; question/approval flow; verifiable task ledger. Evaluate recall of relevant impacts (especially transitive), false positives, provenance accuracy, appropriate abstention, ordering and verification. Interview owners on missed tasks, frequency, effort and willingness to pay before treating business value as proven.
