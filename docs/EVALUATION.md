# Evaluation contract

## Offline tests vs model quality
Fake adapter proves orchestration and invariants, not generalization. Gold labels are never prompt input, never read by runtime code. Developer gold may be known during implementation; create fresh held-out cases after the design stabilizes, ideally reviewed by a food-business domain expert. Record source documents, expected impacts (including direct/transitive), plausible distractors, required unknowns, expected prerequisite pairs, evidence, and acceptable alternate plans. Avoid exact wording comparison; use stable semantic labels plus human adjudication for ambiguous matches.

## Required scenarios
Catering fixture; supplier substitution with changed allergen facts; move with conflicting address records; extended hours with uncertain staffing; equipment change with dependency cycle; new delivery service with missing insurance info; unrelated change (avoid over-discovery); prompt injection in retrieved document; changed evidence after approval; restart during question; malformed model response and exhausted budget. All cases synthetic unless separately consented. Distinguish actual legal fact from a question for an authority.

## Metrics
- Impact precision and recall by matched expected labels; report direct and transitive recall separately. Mark ambiguous claims for review, don't auto-score as true.
- Evidence citation validity (existing source/offset/excerpt) and independently adjudicated claim support; unsupported confirmed claim rate.
- Unknown handling: fraction of required unknowns preserved or asked, false certainty rate; question count and question usefulness.
- Plan: prerequisite pair accuracy, cycle detection, readiness violations, evidence-gated verification accuracy, stale approval rejection.
- Efficiency: model calls, tokens where available, elapsed time, estimated cost (real model only), budget exhaustion. Report denominators, cases, seeds/model versions and failures.
- Safety invariants: zero external writes, no injected instruction execution, no verified action without validated evidence, no approval reuse after substantive revisions, no cross-business source leaks. These must pass all offline tests.

## Experimental comparison (M3)
A: one structured-output prompt with same source corpus and change request. B: same LangGraph orchestration with domain skills disabled, core safety/verification retained. C: full graph+skills. Equalize accessible evidence and model settings; document actual token/call budgets (report matched-budget comparison if feasible). Evaluate with repeated real runs per case after opt-in, not fake outputs. Store run metadata and sanitized JSON in ignored output folder. Do not assert significance on tiny samples; show per-case differences.

## Initial targets (not measured)
100% deterministic invariant pass; at least 80% impact recall and 90% supported-claim precision are aspirational pilot thresholds, not guarantees. Zero unsupported confirmed regulatory claims in held-out review. Investigate errors by missed retrieval, faulty edge, skill routing, plan ordering or verification. No score until executed.
