from __future__ import annotations

import pytest

from changegraph.config import PROJECT_ROOT
from changegraph.knowledge import KnowledgeGraph
from changegraph.models import BusinessEdge, Entity
from changegraph.sources import load_snapshot
from conftest import FIX


@pytest.fixture
def kg():
    return KnowledgeGraph(load_snapshot(FIX / "business.json", [PROJECT_ROOT / "fixtures"]))


def test_demand_on_resource_reaches_consumers_and_prerequisites(kg):
    hops = {(h.dst, h.mode) for h in kg.next_hops("kitchen", "demand")}
    assert hops == {("dine-in", "contention"), ("takeaway", "contention"), ("shift-lead", "load")}


def test_contention_does_not_propagate_through_uses(kg):
    assert kg.next_hops("dine-in", "contention") == []
    assert kg.next_hops("shift-lead", "load") == []


def test_referential_integrity(kg):
    with pytest.raises(ValueError):
        kg.add_edge(BusinessEdge(id="ex", src="kitchen", dst="ghost", kind="uses"))
    with pytest.raises(ValueError):
        kg.add_edge(BusinessEdge(id="e1", src="kitchen", dst="lease", kind="uses"))
    with pytest.raises(ValueError):
        Entity(id="../etc/passwd", kind="resource", label="x")


def test_business_cycles_reported_not_rejected(kg):
    kg.add_edge(BusinessEdge(id="loop", src="shift-lead", dst="kitchen", kind="depends_on"))
    assert kg.business_cycles() == [["kitchen", "shift-lead"]]
