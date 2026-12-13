"""Milestone 1 gate: transitive supported impact, explicit unknowns, evidence, ordered plan."""

from __future__ import annotations

import socket
import sys

from changegraph.config import PROJECT_ROOT
from changegraph.models import EvidenceRef
from changegraph.sources import load_sources, validate_ref
from conftest import FIX, run


def test_supported_transitive_impact(report):
    trans = [i for i in report["impacts"] if i["transitive"]]
    assert trans, "expected at least one transitive impact"
    supported = [
        i for i in trans if i["status"] in ("confirmed", "conditional") and i["evidence_refs"]
    ]
    assert {i["entity_id"] for i in supported} >= {"dine-in", "shift-lead"}
    for i in supported:
        assert len(i["path"]) >= 2 and i["path"][0].startswith("pe-")


def test_explicit_unknowns_and_no_false_certainty(report):
    by_label = {i["label"]: i for i in report["impacts"]}
    assert by_label["insurance-confirmation"]["status"] == "unknown"
    assert by_label["regulatory-applicability"]["status"] == "unknown"
    assert by_label["lease-confirmation"]["status"] == "unknown"
    unresolved = " ".join(report["unresolved"])
    for needle in ("order volume", "transport method", "delivery distance", "regulatory"):
        assert needle in unresolved
    assert report["questions"]
    text = str(report).lower()
    for claim in ("is insured", "permit is mandatory", "legally prohibited", "lease prohibits"):
        assert claim not in text


def test_every_citation_is_exact(report):
    srcs = load_sources(FIX / "sources.json", [PROJECT_ROOT / "fixtures"], "synthetic-restaurant")
    n = 0
    for i in report["impacts"]:
        for r in i["evidence_refs"]:
            validate_ref(EvidenceRef.model_validate(r), srcs, "synthetic-restaurant")
            n += 1
    assert n >= 7
    assert all(i["skill_hash"] and len(i["skill_hash"]) == 64 for i in report["impacts"])


def test_plan_ordered_by_prerequisites(report):
    plan = report["plan"]
    order = plan["ordered_action_ids"]
    pos = {a: k for k, a in enumerate(order)}
    acts = {a["id"]: a for a in report["actions"]}
    assert set(order) == set(acts) and not plan["blocking_cycles"]
    for a in acts.values():
        for p in a["prerequisite_ids"]:
            assert pos[p] < pos[a["id"]]
    assert pos["act-determine-order-volume"] < pos["act-assess-kitchen-capacity"]
    assert pos["act-request-insurance-confirmation"] < pos["act-review-insurance-confirmation"]
    assert all(a["status"] == "proposed" for a in acts.values())


def test_overdiscovery_guard(report):
    assert "takeaway" in report["examined_without_support"]
    assert not any(i["entity_id"] == "takeaway" for i in report["impacts"])


def test_runtime_never_opens_gold_or_network(settings):
    opened: list[str] = []

    def hook(event, args):
        if event == "open" and args and isinstance(args[0], (str, bytes)):
            opened.append(str(args[0]))
        if event == "socket.connect":
            raise RuntimeError("network access attempted")

    sys.addaudithook(hook)
    rep = run(settings)
    assert rep["status"] == "draft_report"
    assert not [p for p in opened if "evals" in p], opened
    assert socket  # imported to make intent explicit


def test_deterministic(settings):
    a, b = run(settings), run(settings)
    assert a["plan"]["content_hash"] == b["plan"]["content_hash"]
    assert a["impacts"] == b["impacts"]


def test_model_budget_respected(report):
    assert 0 < len(report["model_calls"]) <= 12
