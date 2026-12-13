"""LangGraph execution graph for the analysis flow (Milestone 1: through draft report).

Execution nodes control workflow; the business dependency graph lives in knowledge.py.
State holds raw JSON-safe data only; validated Pydantic objects are rebuilt per node.
"""

from __future__ import annotations

import operator
from dataclasses import dataclass
from typing import Annotated, Any, TypedDict

from langgraph.graph import END, START, StateGraph

from .config import Budgets
from .knowledge import SEED_MODE, KnowledgeGraph
from .models import (
    Action,
    BusinessEdge,
    BusinessSnapshot,
    ChangeRequest,
    DiscoveryProposal,
    EdgeProposal,
    EdgeStatus,
    Entity,
    EntityKind,
    EvidenceRef,
    Impact,
    ImpactStatus,
    IntakeProposal,
    PlanProposal,
    Question,
    Source,
    slug,
)
from .models_api import BudgetExceeded, ModelClient, ModelOutputError, ModelRequest
from .planner import build_plan, validate_actions
from .skills import CORE_SKILLS, LoadedSkill, SkillRegistry, route_domain_skills
from .sources import CitationError, validate_ref


class AnalysisState(TypedDict, total=False):
    case_id: str
    snapshot: dict[str, Any]
    change: dict[str, Any]
    sources: dict[str, dict[str, Any]]
    seed_entity_ids: list[str]
    proposed_edges: list[dict[str, Any]]
    selected_skills: list[dict[str, str]]
    frontier: list[dict[str, Any]]
    visited: list[str]
    impacts: list[dict[str, Any]]
    new_impact_ids: list[str]
    examined_without_support: list[str]
    round: int
    plan_attempts: int
    actions: list[dict[str, Any]]
    plan: dict[str, Any] | None
    questions: list[dict[str, Any]]
    unresolved: list[str]
    status: str
    errors: Annotated[list[str], operator.add]
    notes: Annotated[list[str], operator.add]


@dataclass
class Deps:
    registry: SkillRegistry
    client: ModelClient
    budgets: Budgets


# ---------- helpers ----------
def _snap(s: AnalysisState) -> BusinessSnapshot:
    return BusinessSnapshot.model_validate(s["snapshot"])


def _change_entity(change: ChangeRequest) -> Entity:
    return Entity(id=change.id, kind=EntityKind.change, label=change.narrative[:80])


def _kg(s: AnalysisState) -> KnowledgeGraph:
    kg = KnowledgeGraph(_snap(s))
    kg.add_entity(_change_entity(ChangeRequest.model_validate(s["change"])))
    for e in s.get("proposed_edges", []):
        kg.add_edge(BusinessEdge.model_validate(e))
    return kg


def _sources(s: AnalysisState) -> dict[str, Source]:
    return {k: Source.model_validate(v) for k, v in s["sources"].items()}


def _skills(deps: Deps, s: AnalysisState, names: list[str]) -> tuple[LoadedSkill, ...]:
    allowed = {x["name"] for x in s.get("selected_skills", [])}
    out = []
    for n in names:
        if allowed and n not in allowed:
            raise PermissionError(f"skill {n} not selected for this case")
        out.append(deps.registry.load(n))
    return tuple(out)


def _valid_refs(
    refs: list[EvidenceRef], srcs: dict[str, Source], business_id: str, max_chars: int
) -> tuple[list[EvidenceRef], list[str]]:
    good, errs = [], []
    for r in refs:
        try:
            validate_ref(r, srcs, business_id, max_chars)
            good.append(r)
        except CitationError as exc:
            errs.append(f"citation rejected: {exc}")
    return good, errs


def _entities_ctx(kg: KnowledgeGraph) -> list[dict[str, str]]:
    return [{"id": e.id, "kind": e.kind.value, "label": e.label} for e in kg.entities.values()]


def _sources_ctx(srcs: dict[str, Source]) -> list[dict[str, Any]]:
    return [
        {
            "id": x.id,
            "title": x.title,
            "authority": x.authority,
            "synthetic": x.synthetic,
            "text": x.text,
        }
        for x in srcs.values()
    ]


# ---------- graph ----------
def build_analysis_graph(deps: Deps):
    b = deps.budgets

    def intake(s: AnalysisState) -> dict[str, Any]:
        snap = _snap(s)
        change = ChangeRequest.model_validate(s["change"])
        if change.business_id != snap.business_id:
            return {"status": "blocked", "errors": ["change belongs to another business"]}
        if change.snapshot_revision != snap.revision:
            return {"status": "blocked", "errors": ["change targets a different snapshot revision"]}
        kg = _kg({**s, "proposed_edges": []})
        srcs = _sources(s)
        req = ModelRequest(
            "intake",
            (deps.registry.load("change-intake"),),
            {
                "change": change.model_dump(mode="json"),
                "entities": _entities_ctx(kg),
                "sources": _sources_ctx(srcs),
                "unknown_fields": snap.unknown_fields,
            },
            IntakeProposal,
        )
        try:
            prop: IntakeProposal = deps.client.generate(req)  # type: ignore[assignment]
        except (BudgetExceeded, ModelOutputError) as exc:
            return {"status": "blocked", "errors": [str(exc)]}
        edges, frontier, errors = [], [], []
        for i, ep in enumerate(prop.new_edges):
            if ep.src != change.id or ep.dst not in kg.entities or ep.dst == change.id:
                errors.append(f"intake edge rejected: unknown or invalid ids {ep.src}->{ep.dst}")
                continue
            refs, errs = _valid_refs(ep.evidence_refs, srcs, snap.business_id, b.max_excerpt_chars)
            errors += errs
            edge = BusinessEdge(
                id=f"pe-{i + 1}-{slug(ep.dst)}",
                src=ep.src,
                dst=ep.dst,
                kind=ep.kind,
                evidence_refs=refs,
                status=EdgeStatus.evidenced if refs else EdgeStatus.hypothesis,
            )
            edges.append(edge.model_dump(mode="json"))
            frontier.append(
                {
                    "entity_id": ep.dst,
                    "mode": SEED_MODE[ep.kind],
                    "via_edge_id": edge.id,
                    "parent_entity_id": change.id,
                    "depth": 1,
                }
            )
        seeds = [x for x in prop.seed_entity_ids if x in kg.entities]
        return {
            "proposed_edges": edges,
            "frontier": frontier,
            "seed_entity_ids": seeds,
            "errors": errors,
            "visited": [],
            "impacts": [],
            "round": 0,
            "examined_without_support": [],
            "plan_attempts": 0,
            "status": "running",
        }

    def load_context(s: AnalysisState) -> dict[str, Any]:
        snap = _snap(s)
        missing = [x for x in snap.source_ids if x not in s["sources"]]
        notes = [f"Snapshot is synthetic: {snap.synthetic}"]
        cycles = _kg(s).business_cycles()
        if cycles:
            notes.append(f"business cycles present (allowed, reported): {cycles}")
        return {"errors": [f"snapshot cites missing source {m}" for m in missing], "notes": notes}

    def route_skills(s: AnalysisState) -> dict[str, Any]:
        change = ChangeRequest.model_validate(s["change"])
        names = (
            list(CORE_SKILLS)
            + ["change-intake"]
            + route_domain_skills(change.narrative, deps.registry)
        )
        loaded = [deps.registry.load(n) for n in dict.fromkeys(names)]
        return {
            "selected_skills": [
                {"name": x.name, "version": x.version, "sha256": x.sha256} for x in loaded
            ]
        }

    def discover(s: AnalysisState) -> dict[str, Any]:
        kg, srcs = _kg(s), _sources(s)
        snap = _snap(s)
        domain = [
            x["name"]
            for x in s["selected_skills"]
            if x["name"] not in CORE_SKILLS and x["name"] != "change-intake"
        ]
        skills = _skills(deps, s, ["impact-discovery", "evidence-assessment", *domain])
        req = ModelRequest(
            "discover",
            skills,
            {
                "change": s["change"],
                "entities": _entities_ctx(kg),
                "sources": _sources_ctx(srcs),
                "frontier": s["frontier"],
                "domain_scan": s["round"] == 0,
                "seed_entity_ids": s["seed_entity_ids"],
                "unknown_fields": snap.unknown_fields,
                "edges": [e.model_dump(mode="json") for e in kg.edges.values()],
                "existing_labels": [i["label"] for i in s["impacts"]],
            },
            DiscoveryProposal,
        )
        try:
            prop: DiscoveryProposal = deps.client.generate(req)  # type: ignore[assignment]
        except (BudgetExceeded, ModelOutputError) as exc:
            return {
                "errors": [str(exc)],
                "frontier": [],
                "round": s["round"] + 1,
                "new_impact_ids": [],
                "notes": ["discovery stopped early; partial result"],
            }
        return _accept_discovery(s, prop, kg, srcs, skills)

    def _accept_discovery(
        s, prop: DiscoveryProposal, kg: KnowledgeGraph, srcs: dict[str, Source], skills
    ) -> dict[str, Any]:
        snap = _snap(s)
        change_id = s["change"]["id"]
        errors: list[str] = []
        proposed_edges = list(s["proposed_edges"])
        # validate model-proposed edges (from the change node only, in M1)
        edge_for: dict[str, str] = {}
        for ep in prop.new_edges:
            if ep.src != change_id or ep.dst not in kg.entities:
                errors.append(f"edge proposal rejected: {ep.src}->{ep.dst}")
                continue
            refs, errs = _valid_refs(ep.evidence_refs, srcs, snap.business_id, b.max_excerpt_chars)
            errors += errs
            eid = f"pe-{len(proposed_edges) + 1}-{slug(ep.dst)}"
            edge = BusinessEdge(
                id=eid,
                src=ep.src,
                dst=ep.dst,
                kind=ep.kind,
                evidence_refs=refs,
                status=EdgeStatus.evidenced if refs else EdgeStatus.hypothesis,
            )
            kg.add_edge(edge)
            proposed_edges.append(edge.model_dump(mode="json"))
            edge_for.setdefault(ep.dst, eid)
        hashes = {x.name: x.sha256 for x in skills}
        impacts = [dict(i) for i in s["impacts"]]
        by_label = {i["label"]: i for i in impacts}
        by_entity = {i["entity_id"]: i for i in impacts}
        frontier_by_entity = {f["entity_id"]: f for f in s["frontier"]}
        new_ids: list[str] = []
        for p in prop.impacts:
            if p.entity_id not in kg.entities:
                errors.append(f"impact rejected: unknown entity {p.entity_id!r}")
                continue
            if p.origin_skill not in hashes:
                errors.append(f"impact rejected: skill {p.origin_skill!r} was not supplied")
                continue
            # path: parent impact path + validated connecting edge
            path, parent_impact = [], None
            if p.via_edge_id is not None:
                e = kg.edges.get(p.via_edge_id)
                f = frontier_by_entity.get(p.entity_id)
                if e is None or f is None or f["via_edge_id"] != p.via_edge_id:
                    errors.append(f"impact rejected: edge {p.via_edge_id!r} not on frontier")
                    continue
                parent = by_entity.get(f["parent_entity_id"])
                path = (parent["path"] if parent else []) + [p.via_edge_id]
                parent_impact = parent["id"] if parent else None
            elif p.entity_id in edge_for:
                path = [edge_for[p.entity_id]]
            refs, errs = _valid_refs(p.evidence_refs, srcs, snap.business_id, b.max_excerpt_chars)
            errors += errs
            if p.label in by_label:  # dedup: merge evidence of semantically identical impact
                cur = by_label[p.label]
                if cur["status"] == p.status.value:
                    known = {(r["source_id"], r["start"]) for r in cur["evidence_refs"]}
                    cur["evidence_refs"] += [
                        r.model_dump(mode="json")
                        for r in refs
                        if (r.source_id, r.start) not in known
                    ]
                    continue
                label = f"{p.label}-alt"
                cur["status"] = ImpactStatus.disputed.value
                cur["notes"] = cur.get("notes", []) + [f"conflicting candidate {label}"]
                status = ImpactStatus.disputed
            else:
                label, status = p.label, p.status
            if len(impacts) >= b.max_impacts:
                errors.append("impact budget exhausted; remaining proposals truncated")
                break
            imp = Impact(
                id=f"imp-{slug(label)}",
                label=label,
                entity_id=p.entity_id,
                domain=p.domain,
                summary=p.summary,
                path=path,
                transitive=len(path) > 1,
                status=status,
                evidence_refs=refs,
                assumption=p.assumption,
                missing_info=p.missing_info,
                severity=p.severity,
                rationale=p.rationale,
                origin_skill=p.origin_skill,
                skill_hash=hashes[p.origin_skill],
                parent_impact_id=parent_impact,
                counterparty=p.counterparty,
            ).model_dump(mode="json")
            impacts.append(imp)
            by_label[label] = imp
            by_entity.setdefault(p.entity_id, imp)
            new_ids.append(imp["id"])
        examined = sorted(set(s["examined_without_support"]) | set(prop.examined_without_support))
        return {
            "impacts": impacts,
            "proposed_edges": proposed_edges,
            "new_impact_ids": new_ids,
            "examined_without_support": examined,
            "errors": errors,
            "round": s["round"] + 1,
        }

    def retrieve_evidence(s: AnalysisState) -> dict[str, Any]:
        """M1: re-verify every citation against the local corpus (read-only, no live retrieval)."""
        srcs, bid = _sources(s), s["snapshot"]["business_id"]
        impacts, errors = [], []
        for i in s["impacts"]:
            refs = [EvidenceRef.model_validate(r) for r in i["evidence_refs"]]
            good, errs = _valid_refs(refs, srcs, bid, b.max_excerpt_chars)
            errors += errs
            impacts.append({**i, "evidence_refs": [r.model_dump(mode="json") for r in good]})
        return {"impacts": impacts, "errors": errors}

    def assess(s: AnalysisState) -> dict[str, Any]:
        """Deterministic status rules; the model's confidence label is only a proposal."""
        srcs = _sources(s)
        out = []
        for i in s["impacts"]:
            i = dict(i)
            notes = list(i.get("notes", []))
            if not i["evidence_refs"] and i["status"] in ("confirmed", "conditional"):
                i["status"] = "unknown"
                notes.append("hypothesis: no verified excerpt; downgraded to unknown")
            if i["domain"] in ("regulatory", "contracts") and i["status"] == "confirmed":
                i["status"] = "unknown"
                notes.append("regulatory/contract claims require official confirmation")
            if i["status"] == "confirmed" and i["missing_info"]:
                i["status"] = "conditional"
            if any(srcs[r["source_id"]].synthetic for r in i["evidence_refs"]):
                tag = "evidence from SYNTHETIC demo sources; not real-world authority"
                if tag not in notes:
                    notes.append(tag)
            i["notes"] = notes
            out.append(i)
        return {"impacts": out}

    def expand_frontier(s: AnalysisState) -> dict[str, Any]:
        kg = _kg(s)
        rev = s["snapshot"]["revision"]
        visited = set(s["visited"]) | {f"{f['entity_id']}|{rev}|{f['mode']}" for f in s["frontier"]}
        by_id = {i["id"]: i for i in s["impacts"]}
        modes = {f["entity_id"]: f for f in s["frontier"]}
        nxt, notes = [], []
        for iid in s.get("new_impact_ids", []):
            imp = by_id.get(iid)
            f = modes.get(imp["entity_id"]) if imp else None
            if not imp or not f or imp["status"] not in ("confirmed", "conditional"):
                continue  # only supported impacts propagate
            if f["depth"] >= b.max_depth:
                notes.append(f"depth limit reached at {imp['entity_id']}")
                continue
            for hop in kg.next_hops(imp["entity_id"], f["mode"]):
                key = f"{hop.dst}|{rev}|{hop.mode}"
                if key in visited or kg.entities[hop.dst].kind == EntityKind.change:
                    continue
                visited.add(key)
                nxt.append(
                    {
                        "entity_id": hop.dst,
                        "mode": hop.mode,
                        "via_edge_id": hop.edge_id,
                        "parent_entity_id": hop.src,
                        "depth": f["depth"] + 1,
                    }
                )
        return {"frontier": nxt, "visited": sorted(visited), "notes": notes}

    def route_next(s: AnalysisState) -> str:
        if s.get("status") == "blocked":
            return "blocked_report"
        if (
            s["frontier"]
            and s["round"] < b.max_discovery_rounds
            and deps.client.calls < b.max_llm_calls
        ):
            return "discover"
        return "build_plan"

    def after_intake(s: AnalysisState) -> str:
        return "blocked_report" if s.get("status") == "blocked" else "load_context"

    def build_plan_node(s: AnalysisState) -> dict[str, Any]:
        notes = []
        if s["frontier"]:
            notes.append(
                "budget exhausted with unresolved frontier: "
                + ", ".join(f["entity_id"] for f in s["frontier"])
            )
        ctx_impacts = [
            {
                k: i[k]
                for k in (
                    "id",
                    "label",
                    "entity_id",
                    "summary",
                    "status",
                    "missing_info",
                    "severity",
                    "counterparty",
                    "parent_impact_id",
                )
            }
            for i in s["impacts"]
        ]
        req = ModelRequest(
            "plan",
            _skills(deps, s, ["action-planning"]),
            {"impacts": ctx_impacts, "proposed_date": s["change"].get("proposed_date")},
            PlanProposal,
        )
        attempts = s["plan_attempts"] + 1
        try:
            prop: PlanProposal = deps.client.generate(req)  # type: ignore[assignment]
        except (BudgetExceeded, ModelOutputError) as exc:
            return {
                "errors": [str(exc)],
                "plan_attempts": attempts,
                "actions": [],
                "status": "plan_invalid",
                "notes": notes,
            }
        actions = [Action(**a.model_dump()) for a in prop.actions]
        problems = validate_actions(actions, {i["id"] for i in s["impacts"]})
        if problems:
            return {
                "errors": problems,
                "plan_attempts": attempts,
                "actions": [],
                "status": "plan_invalid",
                "notes": notes,
            }
        unresolved = sorted(
            set(prop.unresolved) | {m for i in s["impacts"] for m in i["missing_info"]}
        )
        plan = build_plan(actions, s["snapshot"]["revision"], revision=1, unresolved=unresolved)
        return {
            "actions": [a.model_dump(mode="json") for a in actions],
            "status": "planned",
            "plan": plan.model_dump(mode="json"),
            "plan_attempts": attempts,
            "unresolved": unresolved,
            "notes": notes,
        }

    def after_plan(s: AnalysisState) -> str:
        if s["status"] == "planned":
            return "report_draft"
        if s["plan_attempts"] < b.max_plan_revisions:
            return "build_plan"
        return "blocked_report"

    def report_draft(s: AnalysisState) -> dict[str, Any]:
        """M1: questions are emitted, not asked interactively (interrupts arrive in M2)."""
        qs: list[Question] = []
        seen: set[str] = set()
        ranked = sorted(
            s["impacts"], key=lambda i: ("critical", "high", "medium", "low").index(i["severity"])
        )
        for i in ranked:
            for m in i["missing_info"]:
                if m in seen or len(qs) >= b.max_questions:
                    continue
                seen.add(m)
                linked = [x["id"] for x in s["impacts"] if m in x["missing_info"]]
                qs.append(
                    Question(
                        id=f"q-{slug(m)}",
                        text=f"Please provide or confirm: {m}. "
                        "('unknown' is an acceptable answer.)",
                        why=f"Unresolved for {', '.join(linked)}",
                        impact_ids=linked,
                    )
                )
        for field_ in s["snapshot"].get("unknown_fields", []):
            if (
                field_ not in seen
                and len(qs) < b.max_questions
                and not any(field_ in m for m in seen)
            ):
                seen.add(field_)
                qs.append(
                    Question(
                        id=f"q-{slug(field_)}",
                        text=f"Can you provide: {field_}?",
                        why="Listed as unknown in the business snapshot",
                        impact_ids=[],
                    )
                )
        return {"questions": [q.model_dump(mode="json") for q in qs], "status": "draft_report"}

    def blocked_report(s: AnalysisState) -> dict[str, Any]:
        return {"status": "blocked", "questions": s.get("questions", []), "plan": None}

    g = StateGraph(AnalysisState)
    for name, fn in [
        ("intake", intake),
        ("load_context", load_context),
        ("route_skills", route_skills),
        ("discover", discover),
        ("retrieve_evidence", retrieve_evidence),
        ("assess", assess),
        ("expand_frontier", expand_frontier),
        ("build_plan", build_plan_node),
        ("report_draft", report_draft),
        ("blocked_report", blocked_report),
    ]:
        g.add_node(name, fn)
    g.add_edge(START, "intake")
    g.add_conditional_edges("intake", after_intake, ["load_context", "blocked_report"])
    g.add_edge("load_context", "route_skills")
    g.add_edge("route_skills", "discover")
    g.add_edge("discover", "retrieve_evidence")
    g.add_edge("retrieve_evidence", "assess")
    g.add_edge("assess", "expand_frontier")
    g.add_conditional_edges(
        "expand_frontier", route_next, ["discover", "build_plan", "blocked_report"]
    )
    g.add_conditional_edges(
        "build_plan", after_plan, ["report_draft", "build_plan", "blocked_report"]
    )
    g.add_edge("report_draft", END)
    g.add_edge("blocked_report", END)
    return g.compile()


__all__ = ["AnalysisState", "Deps", "EdgeProposal", "build_analysis_graph"]
