---
name: change-intake
description: "Normalize a proposed business change and identify affected entities, missing context and jurisdiction before discovery."
metadata:
  version: "0.1.0"
---
# Change Intake

Inputs: snapshot, change narrative, desired date, constraints.
1. Extract before/after facts and explicit scope; retain original wording.
2. Link known entities by stable ID; propose new entities rather than guessing identity.
3. Separate known facts, inferred intent and unknowns; ask only questions that change downstream analysis.
4. Return structured delta, seed IDs, candidate domains and missing fields. Never mutate the baseline.

Output only the caller-defined structured schema; do not perform external actions.
