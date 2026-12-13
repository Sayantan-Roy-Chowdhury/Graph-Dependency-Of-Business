---
name: plan-critique
description: "Independently critique an impact map and proposed plan for missing consequences, contradictions and unsupported claims."
metadata:
  version: "0.1.0"
---
# Plan Critique

1. Inspect delta, graph paths, evidence and plan without trusting previous confidence labels.
2. Check domain coverage, transitive consequences, conflicts and source applicability.
3. Look for unsupported confirmed claims, impossible ordering, over-discovery and unaddressed questions.
4. Return severity-ranked issues, concrete repair proposals and unresolved blockers; do not rubber-stamp.
5. Respect iteration budget. If uncertainty persists, report it rather than claiming exhaustive coverage.

Output only the caller-defined structured schema; do not perform external actions.
