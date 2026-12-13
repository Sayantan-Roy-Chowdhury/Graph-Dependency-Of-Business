"""Deterministic action-DAG validation and ordering (prerequisite -> dependent).

Cycles are detected with SCCs and block every action in or downstream of them; no
edge is silently dropped.
"""

from __future__ import annotations

import hashlib
import json

import networkx as nx

from .models import Action, Plan, Severity

PRIORITY_RANK = {Severity.critical: 0, Severity.high: 1, Severity.medium: 2, Severity.low: 3}


class PlanValidationError(ValueError):
    pass


def validate_actions(actions: list[Action], impact_ids: set[str]) -> list[str]:
    """Return a list of problems (empty if referentially valid)."""
    problems: list[str] = []
    ids = [a.id for a in actions]
    if len(ids) != len(set(ids)):
        problems.append("duplicate action ids")
    known = set(ids)
    for a in actions:
        for p in a.prerequisite_ids:
            if p not in known:
                problems.append(f"{a.id}: unknown prerequisite {p}")
            if p == a.id:
                problems.append(f"{a.id}: self prerequisite")
        for i in a.impact_ids:
            if i not in impact_ids:
                problems.append(f"{a.id}: unknown impact {i}")
    return problems


def content_hash(payload: object) -> str:
    canon = json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(canon.encode()).hexdigest()


def build_plan(
    actions: list[Action], snapshot_revision: int, revision: int, unresolved: list[str]
) -> Plan:
    dag = nx.DiGraph()
    by_id = {a.id: a for a in actions}
    for a in actions:
        dag.add_node(a.id)
        for p in a.prerequisite_ids:
            if p in by_id:
                dag.add_edge(p, a.id)
    cycles = [sorted(c) for c in nx.strongly_connected_components(dag) if len(c) > 1]
    cycles += [[n] for n in dag.nodes if dag.has_edge(n, n)]
    cycles.sort()
    in_cycle = {n for c in cycles for n in c}
    blocked = set(in_cycle)
    for n in in_cycle:
        blocked |= nx.descendants(dag, n)
    acyclic = dag.subgraph([n for n in dag.nodes if n not in blocked])

    def key(n: str) -> tuple[int, str]:
        return (PRIORITY_RANK[by_id[n].priority], n)

    ordered = list(nx.lexicographical_topological_sort(acyclic, key=key))
    substantive = {
        "snapshot_revision": snapshot_revision,
        "actions": [a.model_dump(mode="json") for a in sorted(actions, key=lambda a: a.id)],
        "unresolved": sorted(unresolved),
    }
    return Plan(
        revision=revision,
        snapshot_revision=snapshot_revision,
        ordered_action_ids=ordered,
        blocked_action_ids=sorted(blocked),
        blocking_cycles=cycles,
        content_hash=content_hash(substantive),
        unresolved=sorted(unresolved),
    )
