"""Typed business dependency graph (separate from the execution graph and the action DAG).

Edge directions: affects = cause -> effect; depends_on = dependent -> prerequisite;
uses = consumer -> resource. Propagation follows explicit per-mode rules, not reachability.
"""

from __future__ import annotations

from dataclasses import dataclass

import networkx as nx

from .models import BusinessEdge, BusinessSnapshot, EdgeKind, Entity

# How an entity was reached determines which relations may carry impact onward.
#   demand:     the entity (a resource) receives new demand from a consumer
#   contention: the entity competes for a resource under new demand
#   load:       the entity is a prerequisite of something under new demand
#   affected:   generic causal effect
# Rules: mode -> list of (edge kind, direction, next mode)
TRAVERSAL_RULES: dict[str, list[tuple[EdgeKind, str, str]]] = {
    "demand": [(EdgeKind.uses, "inverse", "contention"), (EdgeKind.depends_on, "forward", "load")],
    "affected": [
        (EdgeKind.affects, "forward", "affected"),
        (EdgeKind.depends_on, "inverse", "affected"),
        (EdgeKind.uses, "inverse", "contention"),
    ],
    "contention": [(EdgeKind.affects, "forward", "affected")],
    "load": [(EdgeKind.affects, "forward", "affected")],
}

SEED_MODE = {EdgeKind.uses: "demand", EdgeKind.affects: "affected", EdgeKind.depends_on: "load"}


@dataclass(frozen=True)
class Hop:
    edge_id: str
    src: str
    dst: str
    kind: EdgeKind
    direction: str
    mode: str


class KnowledgeGraph:
    def __init__(self, snapshot: BusinessSnapshot) -> None:
        self.business_id = snapshot.business_id
        self.g = nx.MultiDiGraph()
        self.entities: dict[str, Entity] = {}
        self.edges: dict[str, BusinessEdge] = {}
        for e in snapshot.entities:
            self.add_entity(e)
        for edge in snapshot.edges:
            self.add_edge(edge)

    def add_entity(self, entity: Entity) -> None:
        if entity.id in self.entities:
            raise ValueError(f"duplicate entity {entity.id}")
        self.entities[entity.id] = entity
        self.g.add_node(entity.id)

    def add_edge(self, edge: BusinessEdge) -> None:
        if edge.id in self.edges:
            raise ValueError(f"duplicate edge {edge.id}")
        if edge.src not in self.entities or edge.dst not in self.entities:
            raise ValueError(f"edge {edge.id} references unknown entity")
        if edge.src == edge.dst:
            raise ValueError(f"self-loop edge {edge.id}")
        self.edges[edge.id] = edge
        self.g.add_edge(edge.src, edge.dst, key=edge.id, kind=edge.kind)

    def next_hops(self, entity_id: str, mode: str) -> list[Hop]:
        hops: list[Hop] = []
        for kind, direction, next_mode in TRAVERSAL_RULES.get(mode, []):
            if direction == "forward":
                items = [(u, v, k) for u, v, k in self.g.out_edges(entity_id, keys=True)]
                pairs = [(k, v) for _, v, k in items]
            else:
                items = [(u, v, k) for u, v, k in self.g.in_edges(entity_id, keys=True)]
                pairs = [(k, u) for u, _, k in items]
            for eid, other in sorted(pairs):
                if self.edges[eid].kind == kind:
                    hops.append(Hop(eid, entity_id, other, kind, direction, next_mode))
        return hops

    def business_cycles(self) -> list[list[str]]:
        """Business cycles are possible and allowed; reported, never auto-broken."""
        return [sorted(c) for c in nx.simple_cycles(nx.DiGraph(self.g))]
