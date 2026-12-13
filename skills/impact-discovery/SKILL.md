---
name: impact-discovery
description: "Discover direct and transitive operational consequences and candidate dependency edges when a business changes."
metadata:
  version: "0.1.0"
---
# Impact Discovery

Inputs: typed business graph, delta, frontier, existing impacts.
1. For each changed entity, inspect typed outgoing and inverse dependent relationships where justified.
2. Propose affected entities across domains, including impacts beyond first hop. Record path, direction, causal rationale and evidence.
3. Distinguish known edges from hypotheses. Do not infer that every adjacent node is affected.
4. Deduplicate semantically identical impacts; retain conflicting candidates separately.
5. Return new edge/impact proposals, frontier and unresolved gaps; never assert completion.

Output only the caller-defined structured schema; do not perform external actions.
