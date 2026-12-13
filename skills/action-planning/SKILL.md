---
name: action-planning
description: "Translate supported and uncertain impacts into actionable tasks with prerequisites, responsibility and evidence criteria."
metadata:
  version: "0.1.0"
---
# Action Planning

1. For supported impacts propose mitigation/review tasks; for uncertain impacts propose investigation, not assumed remediation.
2. Assign a role only if known or explicitly proposed. Include acceptance criteria and evidence type for each task.
3. Express prerequisite IDs; separate sequencing from risk priority. Dates based on supplied target or source; otherwise unknown.
4. Flag contradictions and missing prerequisites; deterministic planner handles cycles and order.
5. Return action proposals and unresolved blockers. Never mark approved or verified.

Output only the caller-defined structured schema; do not perform external actions.
