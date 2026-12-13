"""Render analysis results as JSON-safe dict and Markdown."""

from __future__ import annotations

from typing import Any

from .models_api import FAKE_LABEL


def build_report(
    state: dict[str, Any], model_log: list[dict[str, Any]], adapter_name: str
) -> dict[str, Any]:
    return {
        "case_id": state["case_id"],
        "status": state.get("status"),
        "synthetic": state["snapshot"].get("synthetic", False),
        "model_adapter": FAKE_LABEL if adapter_name == "offline-fake" else adapter_name,
        "change": state["change"],
        "selected_skills": state.get("selected_skills", []),
        "proposed_edges": state.get("proposed_edges", []),
        "impacts": state.get("impacts", []),
        "examined_without_support": state.get("examined_without_support", []),
        "questions": state.get("questions", []),
        "actions": state.get("actions", []),
        "plan": state.get("plan"),
        "unresolved": state.get("unresolved", []),
        "unresolved_frontier": state.get("frontier", []),
        "errors": state.get("errors", []),
        "notes": state.get("notes", []),
        "model_calls": model_log,
    }


def _ref(r: dict[str, Any]) -> str:
    return f'[{r["source_id"]}:{r["start"]}-{r["end"]}] "{r["excerpt"]}"'


def to_markdown(rep: dict[str, Any]) -> str:
    L = [f"# ChangeGraph draft report — {rep['case_id']}", ""]
    if rep["synthetic"]:
        L.append(
            "> **SYNTHETIC DEMO DATA.** Sources are fictional and are not legal, insurance "
            "or regulatory authority. Nothing here is a compliance conclusion."
        )
    L += [
        f"> Model adapter: {rep['model_adapter']}",
        "",
        f"**Change:** {rep['change']['narrative']} (proposed {rep['change'].get('proposed_date')})",
        f"**Status:** {rep['status']}",
        "",
        "## Impacts",
        "",
    ]
    edges = {e["id"]: e for e in rep["proposed_edges"]}
    for i in rep["impacts"]:
        kind = "transitive" if i["transitive"] else "direct"
        path = (
            " → ".join(
                f"{edges[p]['src']}-{edges[p]['kind']}->{edges[p]['dst']}" if p in edges else p
                for p in i["path"]
            )
            or "(domain scan)"
        )
        L += [
            f"### {i['id']} — {i['status'].upper()} · {kind} · {i['severity']}",
            f"{i['summary']}",
            f"- Path: {path}",
            f"- Skill: {i['origin_skill']} ({i['skill_hash'][:12]})",
        ]
        if i["missing_info"]:
            L.append(f"- Unknown: {', '.join(i['missing_info'])}")
        for r in i["evidence_refs"]:
            L.append(f"- Evidence: {_ref(r)}")
        for n in i.get("notes", []):
            L.append(f"- Note: {n}")
        L.append("")
    if rep["examined_without_support"]:
        L += ["Examined, no supported impact: " + ", ".join(rep["examined_without_support"]), ""]
    L += ["## Questions for the owner (not yet asked interactively)", ""]
    L += [f"- {q['text']} — {q['why']}" for q in rep["questions"]] + [""]
    plan = rep.get("plan")
    if plan:
        acts = {a["id"]: a for a in rep["actions"]}
        L += [
            f"## Draft plan (revision {plan['revision']}, hash {plan['content_hash'][:12]}) — "
            "NOT approved",
            "",
        ]
        for n, aid in enumerate(plan["ordered_action_ids"], 1):
            a = acts[aid]
            pre = ", ".join(a["prerequisite_ids"]) or "none"
            L.append(
                f"{n}. [{a['priority']}] {a['title']} (`{aid}`; after: {pre}; "
                f"evidence: {a['required_evidence_type']})"
            )
        if plan["blocking_cycles"]:
            L.append(f"\nBlocked by cycles: {plan['blocking_cycles']}")
        L.append("")
    if rep["errors"]:
        L += ["## Validation errors", ""] + [f"- {e}" for e in rep["errors"]] + [""]
    calls = rep["model_calls"]
    L.append(f"Model calls: {len(calls)} ({', '.join(c['task'] for c in calls)})")
    return "\n".join(L) + "\n"
