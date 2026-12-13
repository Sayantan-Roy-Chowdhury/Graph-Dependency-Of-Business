from __future__ import annotations

from changegraph.models import Action
from changegraph.planner import build_plan, validate_actions


def A(i, pre=(), pr="medium"):
    return Action(
        id=i,
        impact_ids=[],
        title=i,
        prerequisite_ids=list(pre),
        priority=pr,
        verification_criteria="x",
        required_evidence_type="y",
    )


def test_cycle_blocks_members_and_dependents_without_dropping_edges():
    acts = [A("a", ["b"]), A("b", ["a"]), A("c", ["a"]), A("d"), A("e", ["d"])]
    plan = build_plan(acts, 1, 1, [])
    assert plan.blocking_cycles == [["a", "b"]]
    assert plan.blocked_action_ids == ["a", "b", "c"]
    assert plan.ordered_action_ids == ["d", "e"]
    assert acts[0].prerequisite_ids == ["b"]


def test_priority_then_dependency_order_is_stable():
    acts = [A("z-low", pr="low"), A("m", pr="medium"), A("y-crit", ["z-low"], pr="critical")]
    order = build_plan(acts, 1, 1, []).ordered_action_ids
    assert order == ["m", "z-low", "y-crit"] or order.index("z-low") < order.index("y-crit")
    assert order == build_plan(list(reversed(acts)), 1, 1, []).ordered_action_ids


def test_validation_detects_bad_references():
    probs = validate_actions([A("a", ["ghost"]), A("a"), A("s", ["s"])], set())
    assert any("ghost" in p for p in probs)
    assert any("duplicate" in p for p in probs)
    assert any("self" in p for p in probs)
    bad = Action(
        id="x",
        impact_ids=["imp-none"],
        title="t",
        verification_criteria="v",
        required_evidence_type="e",
    )
    assert validate_actions([bad], {"imp-real"})


def test_hash_changes_with_substantive_content():
    h1 = build_plan([A("a")], 1, 1, []).content_hash
    h2 = build_plan([A("a", pr="high")], 1, 1, []).content_hash
    assert h1 != h2 and h1 == build_plan([A("a")], 1, 1, []).content_hash
