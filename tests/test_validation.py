"""Model outputs are proposals: malformed IDs, bad citations, duplicates, bad JSON, budgets."""

from __future__ import annotations

import copy
from dataclasses import replace

from changegraph.models_api import OfflineFakeModel
from conftest import run


class Scripted(OfflineFakeModel):
    """Wraps the fake and mutates discovery output of the first round."""

    def __init__(self, mutate=None, broken_tasks=()):
        super().__init__()
        self.mutate, self.broken = mutate, set(broken_tasks)

    def generate(self, request):
        out = super().generate(request)
        if request.task in self.broken:
            return {"garbage": True}
        if request.task == "discover" and self.mutate and request.context["domain_scan"]:
            out = self.mutate(copy.deepcopy(out))
        return out


def _first(out):
    return out["impacts"][0]


def test_unknown_entity_and_unsupplied_skill_rejected(settings):
    def m(out):
        bad = dict(_first(out), label="ghost-impact", entity_id="no-such-entity")
        sneaky = dict(_first(out), label="finance", origin_skill="finance-capacity")
        out["impacts"] += [bad, sneaky]
        return out

    rep = run(settings, adapter=Scripted(m))
    labels = {i["label"] for i in rep["impacts"]}
    assert "ghost-impact" not in labels and "finance" not in labels
    assert any("unknown entity" in e for e in rep["errors"])
    assert any("not supplied" in e for e in rep["errors"])


def test_invalid_citation_downgrades_to_unknown(settings):
    def m(out):
        imp = _first(out)
        for r in imp["evidence_refs"]:
            r["excerpt"] = "Fabricated quote."
        return out

    rep = run(settings, adapter=Scripted(m))
    kitchen = next(i for i in rep["impacts"] if i["entity_id"] == "kitchen")
    assert kitchen["status"] == "unknown" and not kitchen["evidence_refs"]
    assert any("hypothesis" in n for n in kitchen["notes"])
    assert any("citation rejected" in e for e in rep["errors"])
    # unsupported impact does not propagate transitively
    assert not any(i["transitive"] for i in rep["impacts"])


def test_duplicates_merge_and_conflicts_are_disputed(settings):
    def m(out):
        out["impacts"].append(copy.deepcopy(_first(out)))
        conflict = copy.deepcopy(out["impacts"][1])
        conflict["status"] = "confirmed"
        out["impacts"].append(conflict)
        return out

    rep = run(settings, adapter=Scripted(m))
    labels = [i["label"] for i in rep["impacts"]]
    assert labels.count("kitchen-capacity") == 1
    disputed = [i for i in rep["impacts"] if i["status"] == "disputed"]
    assert len(disputed) == 2 and any(i["label"].endswith("-alt") for i in disputed)


def test_malformed_model_output_blocks_after_one_repair(settings):
    rep = run(settings, adapter=Scripted(broken_tasks={"intake"}))
    assert rep["status"] == "blocked" and rep["plan"] is None
    assert [c["ok"] for c in rep["model_calls"]] == [False, False]


def test_malformed_plan_output_yields_blocked_not_invented(settings):
    rep = run(settings, adapter=Scripted(broken_tasks={"plan"}))
    assert rep["status"] == "blocked" and rep["impacts"]


def test_exhausted_budget_reports_partial(settings):
    small = replace(settings, budgets=replace(settings.budgets, max_llm_calls=2))
    rep = run(small)
    assert rep["status"] == "blocked"
    assert len(rep["model_calls"]) == 2
    assert any("budget" in e for e in rep["errors"])
