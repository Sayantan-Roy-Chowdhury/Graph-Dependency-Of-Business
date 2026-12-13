"""OFFLINE FAKE model adapter — deterministic, rule-based, NOT an LLM.

It sees only the rendered request (trusted skill texts + untrusted structured context),
never files and never evaluation labels. Its keyword heuristics are fitted to synthetic
fixtures; its output proves orchestration and invariants, not reasoning quality.
Domain rules fire only when the corresponding skill body was actually supplied.
"""

from __future__ import annotations

import re
from typing import Any

from ..models import slug
from .base import ModelRequest

FAKE_LABEL = "offline-fake (deterministic rules; not model reasoning)"
_STOP = {"start", "offering", "using", "with", "from", "that", "this", "the", "and", "existing"}
UNCERTAIN = (
    "not been confirmed",
    "not established",
    "not yet known",
    "has not been",
    "should be discussed",
    "not confirmed",
)
_SENT = re.compile(r"[^.!?]+[.!?]")


def _sentences(text: str) -> list[tuple[int, int, str]]:
    out = []
    for m in _SENT.finditer(text):
        raw = m.group(0)
        lead = len(raw) - len(raw.lstrip())
        out.append((m.start() + lead, m.end(), text[m.start() + lead : m.end()]))
    return out


def _terms(narrative: str) -> set[str]:
    words = re.findall(r"[a-z][a-z\-]+", narrative.lower())
    return {w for w in words if len(w) >= 5 and w not in _STOP}


def _has_term(sentence: str, terms: set[str]) -> bool:
    low = sentence.lower()
    return any(t in low for t in terms)


def _key(label: str) -> str:
    """Entity keyword: label minus generic qualifiers (e.g. 'Main kitchen' -> 'kitchen')."""
    words = re.findall(r"[a-z][a-z\-]+", label.lower())
    return " ".join(w for w in words if w not in {"main", "summary", "inventory"})


def _ref(src: dict[str, Any], start: int, end: int, sentence: str, scope: str) -> dict:
    return {
        "source_id": src["id"],
        "excerpt": sentence,
        "start": start,
        "end": end,
        "claim_scope": scope,
    }


class OfflineFakeModel:
    name = "offline-fake"

    def __init__(self) -> None:
        self.received: list[dict[str, Any]] = []

    def generate(self, request: ModelRequest) -> dict[str, Any]:
        self.received.append(
            {
                "task": request.task,
                "messages": request.messages(),
                "skills": [s.name for s in request.skills],
            }
        )
        handler = getattr(self, f"_{request.task}")
        return handler(request.context, {s.name for s in request.skills})

    # ---- intake ----
    def _intake(self, ctx: dict[str, Any], skills: set[str]) -> dict[str, Any]:
        narrative = ctx["change"]["narrative"].lower()
        edges, seeds = [], []
        for ent in ctx["entities"]:
            if ent["kind"] == "change":
                continue
            key = _key(ent["label"])
            if key not in narrative:
                continue
            kind = "uses" if re.search(r"\bus(e|ing)\b", narrative) else "affects"
            refs = []
            for src in ctx["sources"]:
                for s, e, sent in _sentences(src["text"]):
                    low = sent.lower()
                    if (
                        key in low
                        and any(t in low for t in ("catering", "off-site"))
                        and "no " not in low
                    ):
                        refs.append(_ref(src, s, e, sent, f"change {kind} {ent['id']}"))
            edges.append(
                {
                    "src": ctx["change"]["id"],
                    "dst": ent["id"],
                    "kind": kind,
                    "rationale": f"Change narrative references the {ent['label']}.",
                    "evidence_refs": refs,
                }
            )
            seeds.append(ent["id"])
        return {
            "seed_entity_ids": seeds,
            "new_edges": edges,
            "candidate_domains": sorted(skills - {"change-intake"}),
            "missing_fields": list(ctx.get("unknown_fields", [])),
        }

    # ---- discovery ----
    def _discover(self, ctx: dict[str, Any], skills: set[str]) -> dict[str, Any]:
        terms = _terms(ctx["change"]["narrative"])
        ents = {e["id"]: e for e in ctx["entities"]}
        unknowns = ctx.get("unknown_fields", [])
        impacts, new_edges, examined = [], [], []
        if "operations-suppliers" in skills:
            for item in ctx["frontier"]:
                ent = ents[item["entity_id"]]
                key = _key(ent["label"])
                refs = []
                for src in ctx["sources"]:
                    for s, e, sent in _sentences(src["text"]):
                        own_terms = terms - set(key.split())
                        if key in sent.lower() and _has_term(sent, own_terms):
                            refs.append(_ref(src, s, e, sent, f"{ent['id']} under {item['mode']}"))
                if not refs:
                    examined.append(ent["id"])
                    continue
                mode = item["mode"]
                label, summary = {
                    "demand": (
                        f"{ent['id']}-capacity",
                        f"Catering adds demand on the {ent['label'].lower()}.",
                    ),
                    "contention": (
                        f"{ent['id']}-scheduling-conflict",
                        f"{ent['label']} competes for a resource the change uses.",
                    ),
                    "load": (
                        f"{ent['id']}-availability",
                        f"{ent['label']} is a prerequisite of a resource under new demand.",
                    ),
                }.get(mode, (f"{ent['id']}-affected", f"{ent['label']} may be affected."))
                missing = [u for u in unknowns if "volume" in u] if mode == "demand" else []
                impacts.append(
                    {
                        "label": label,
                        "entity_id": ent["id"],
                        "domain": "operations",
                        "summary": summary,
                        "via_edge_id": item["via_edge_id"],
                        "parent_entity_id": item["parent_entity_id"],
                        "status": "conditional" if missing else "confirmed",
                        "evidence_refs": refs,
                        "missing_info": missing,
                        "assumption": "Catering prep overlaps the Friday dine-in window."
                        if mode == "demand"
                        else None,
                        "severity": "high",
                        "origin_skill": "operations-suppliers",
                        "rationale": f"Reached via {item['via_edge_id']} ({mode}); sources tie "
                        f"{ent['label'].lower()} to the changed schedule.",
                    }
                )
        if ctx.get("domain_scan"):
            impacts += self._domain_scan(ctx, skills, ents, unknowns, new_edges)
        return {"impacts": impacts, "new_edges": new_edges, "examined_without_support": examined}

    def _domain_scan(self, ctx, skills, ents, unknowns, new_edges) -> list[dict]:
        out = []
        change_id = ctx["change"]["id"]
        seeds = set(ctx.get("seed_entity_ids", []))
        for ent in ctx["entities"]:
            if ent["id"] in seeds or ent["kind"] == "change":
                continue
            key = _key(ent["label"])
            if ent["kind"] == "contract" and "insurance-contracts" in skills:
                for src in ctx["sources"]:
                    if src["authority"] != "contract" or key not in src["title"].lower():
                        continue
                    refs = [
                        _ref(src, s, e, t, f"{ent['id']} scope")
                        for s, e, t in _sentences(src["text"])
                    ]
                    if not any(u in src["text"] for u in UNCERTAIN):
                        continue
                    cp = next(
                        (c for c in ("broker", "landlord", "insurer") if c in src["text"].lower()),
                        None,
                    )
                    out.append(
                        self._scan_impact(
                            f"{ent['id']}-confirmation",
                            ent,
                            "insurance-contracts",
                            "contracts",
                            f"Current {ent['label'].lower()} wording does not establish whether "
                            "the change is within scope.",
                            "unknown",
                            refs,
                            [f"{key} applicability to the change"],
                            "critical" if ent["id"] == "insurance" else "high",
                            cp,
                            change_id,
                            new_edges,
                        )
                    )
            if ent["kind"] == "resource" and "operations-suppliers" in skills:
                for src in ctx["sources"]:
                    if key not in src["text"].lower():
                        continue
                    refs = [
                        _ref(src, s, e, t, f"{ent['id']} gap")
                        for s, e, t in _sentences(src["text"])
                        if re.search(r"\bno\b|\bonly\b", t.lower())
                    ]
                    if refs:
                        missing = [u for u in unknowns if "transport" in u or "distance" in u]
                        out.append(
                            self._scan_impact(
                                f"{ent['id']}-transport-gap",
                                ent,
                                "operations-suppliers",
                                "operations",
                                "Current stock does not include transport-ready "
                                "containers; need depends on transport method and distance.",
                                "conditional",
                                refs,
                                missing,
                                "medium",
                                None,
                                change_id,
                                new_edges,
                            )
                        )
        if "regulatory-review" in skills:
            for src in ctx["sources"]:
                for s, e, t in _sentences(src["text"]):
                    if "authority" in t.lower() and "not" in t.lower():
                        missing = ["regulatory applicability"] + [
                            u for u in unknowns if "permission" in u
                        ]
                        out.append(
                            {
                                "label": "regulatory-applicability",
                                "entity_id": change_id,
                                "domain": "regulatory",
                                "via_edge_id": None,
                                "parent_entity_id": None,
                                "summary": "Applicability of permits, food transport and "
                                "temperature-control rules to off-site catering is "
                                "unconfirmed. No specific requirement is asserted.",
                                "status": "unknown",
                                "missing_info": missing,
                                "evidence_refs": [_ref(src, s, e, t, "regulator not consulted")],
                                "severity": "critical",
                                "origin_skill": "regulatory-review",
                                "rationale": "Off-site food service; authority not yet consulted.",
                                "counterparty": "local public health / municipal authority",
                            }
                        )
        return out

    @staticmethod
    def _scan_impact(
        label,
        ent,
        skill,
        domain,
        summary,
        status,
        refs,
        missing,
        severity,
        cp,
        change_id,
        new_edges,
    ) -> dict:
        new_edges.append(
            {
                "src": change_id,
                "dst": ent["id"],
                "kind": "affects",
                "rationale": f"Hypothesized: change may affect {ent['label']}.",
                "evidence_refs": refs[-1:],
            }
        )
        return {
            "label": label,
            "entity_id": ent["id"],
            "domain": domain,
            "summary": summary,
            "via_edge_id": None,
            "parent_entity_id": change_id,
            "status": status,
            "evidence_refs": refs,
            "missing_info": missing,
            "severity": severity,
            "origin_skill": skill,
            "counterparty": cp,
            "rationale": f"{skill} compared the change with {ent['label']} evidence.",
        }

    # ---- planning ----
    def _plan(self, ctx: dict[str, Any], skills: set[str]) -> dict[str, Any]:
        if "action-planning" not in skills:
            return {"actions": [], "unresolved": ["action-planning skill not supplied"]}
        actions: dict[str, dict] = {}
        label_of = {i["id"]: i["label"] for i in ctx["impacts"]}

        def det(m: str, impact_id: str) -> str:
            aid = f"act-determine-{slug(m)}"
            a = actions.setdefault(
                aid,
                {
                    "id": aid,
                    "impact_ids": [],
                    "title": f"Determine {m}",
                    "responsible_role": "owner",
                    "priority": "high",
                    "verification_criteria": f"A documented value or estimate for {m}.",
                    "required_evidence_type": "owner-provided written estimate",
                },
            )
            a["impact_ids"].append(impact_id)
            return aid

        for imp in ctx["impacts"]:
            lab, iid = imp["label"], imp["id"]
            if imp.get("counterparty"):
                ask = f"act-request-{lab}"
                actions[ask] = {
                    "id": ask,
                    "impact_ids": [iid],
                    "responsible_role": "owner",
                    "title": f"Draft (not send) a request to {imp['counterparty']} about: "
                    f"{imp['summary']}",
                    "priority": imp["severity"],
                    "verification_criteria": "Owner-approved request recorded as sent by owner.",
                    "required_evidence_type": "copy of request sent by owner",
                }
                rev = f"act-review-{lab}"
                actions[rev] = {
                    "id": rev,
                    "impact_ids": [iid],
                    "prerequisite_ids": [ask],
                    "title": f"Review written response from {imp['counterparty']}",
                    "responsible_role": "owner",
                    "priority": imp["severity"],
                    "verification_criteria": f"Written confirmation from {imp['counterparty']} "
                    "addressing the change scope.",
                    "required_evidence_type": "third-party written confirmation",
                }
                continue
            pre = [det(m, iid) for m in imp["missing_info"]]
            parent = imp.get("parent_impact_id")
            if parent and parent in label_of:
                pre.append(f"act-assess-{label_of[parent]}")
            aid = f"act-assess-{lab}"
            actions[aid] = {
                "id": aid,
                "impact_ids": [iid],
                "prerequisite_ids": pre,
                "title": f"Assess and resolve: {imp['summary']}",
                "responsible_role": "owner"
                if imp["entity_id"] != "shift-lead"
                else "owner with shift lead",
                "priority": imp["severity"],
                "verification_criteria": "Documented decision addressing the cited conflict.",
                "required_evidence_type": "updated schedule/roster or purchase record",
            }
        unresolved = sorted({m for i in ctx["impacts"] for m in i["missing_info"]})
        return {
            "actions": sorted(actions.values(), key=lambda a: a["id"]),
            "unresolved": unresolved,
        }
