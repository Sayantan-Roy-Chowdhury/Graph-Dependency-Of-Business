"""Typed domain models (Pydantic v2). Validated at every boundary."""

from __future__ import annotations

import re
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator

ID_PATTERN = re.compile(r"^[a-z0-9][a-z0-9\-_.:]{0,79}$")


def check_id(value: str) -> str:
    if not ID_PATTERN.fullmatch(value):
        raise ValueError(f"malformed id: {value!r}")
    return value


def slug(text: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return s[:60] or "x"


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=False)


# ---------- enums ----------
class EntityKind(StrEnum):
    change = "change"
    service = "service"
    process = "process"
    resource = "resource"
    role = "role"
    person = "person"
    contract = "contract"
    system = "system"
    obligation = "obligation"
    location = "location"


class EdgeKind(StrEnum):
    affects = "affects"  # cause -> candidate effect
    depends_on = "depends_on"  # dependent -> prerequisite
    uses = "uses"  # consumer -> resource


class EdgeStatus(StrEnum):
    profile = "profile"  # asserted by the business snapshot
    evidenced = "evidenced"  # proposed and backed by a validated excerpt
    hypothesis = "hypothesis"  # proposed without validated excerpt


class ImpactStatus(StrEnum):
    confirmed = "confirmed"  # supported within scope; NOT legal approval
    conditional = "conditional"
    unknown = "unknown"
    disputed = "disputed"


class Severity(StrEnum):
    critical = "critical"
    high = "high"
    medium = "medium"
    low = "low"


class ActionStatus(StrEnum):
    proposed = "proposed"
    approved = "approved"
    in_progress = "in_progress"
    blocked = "blocked"
    evidence_submitted = "evidence_submitted"
    verified = "verified"
    rejected = "rejected"
    reopened = "reopened"


# ---------- sources & evidence ----------
class Source(Strict):
    id: str
    business_id: str
    origin: str
    title: str
    authority: str
    synthetic: bool
    captured_at: str
    effective_date: str | None = None
    sha256: str
    text: str

    _v = field_validator("id", "business_id")(check_id)


class EvidenceRef(Strict):
    source_id: str
    excerpt: str | None = None  # None = source-level reference (no excerpt)
    start: int | None = None
    end: int | None = None
    claim_scope: str = ""


# ---------- business graph ----------
class Entity(Strict):
    id: str
    kind: EntityKind
    label: str
    attributes: dict[str, Any] = Field(default_factory=dict)
    evidence_refs: list[EvidenceRef] = Field(default_factory=list)

    _v = field_validator("id")(check_id)


class BusinessEdge(Strict):
    id: str
    src: str
    dst: str
    kind: EdgeKind
    evidence_refs: list[EvidenceRef] = Field(default_factory=list)
    status: EdgeStatus = EdgeStatus.profile

    _v = field_validator("id", "src", "dst")(check_id)


class BusinessSnapshot(Strict):
    id: str
    business_id: str
    revision: int
    sector: str
    jurisdiction: dict[str, str]
    synthetic: bool = False
    entities: list[Entity]
    edges: list[BusinessEdge]
    source_ids: list[str]
    unknown_fields: list[str] = Field(default_factory=list)

    _v = field_validator("id", "business_id")(check_id)


class ChangeRequest(Strict):
    id: str
    business_id: str
    snapshot_revision: int
    narrative: str
    proposed_date: str | None = None
    constraints: list[str] = Field(default_factory=list)
    source_ids: list[str] = Field(default_factory=list)
    delta: dict[str, Any] = Field(default_factory=dict)

    _v = field_validator("id", "business_id")(check_id)


# ---------- analysis results ----------
class Impact(Strict):
    id: str
    label: str
    entity_id: str
    domain: str
    summary: str
    path: list[str]  # edge IDs from the change node
    transitive: bool
    status: ImpactStatus
    evidence_refs: list[EvidenceRef]
    assumption: str | None = None
    missing_info: list[str] = Field(default_factory=list)
    severity: Severity
    rationale: str
    origin_skill: str
    skill_hash: str
    parent_impact_id: str | None = None
    counterparty: str | None = None
    notes: list[str] = Field(default_factory=list)


class Question(Strict):
    id: str
    text: str
    why: str
    impact_ids: list[str]
    expected_response_type: str = "text"


class Action(Strict):
    id: str
    impact_ids: list[str]
    title: str
    responsible_role: str | None = None
    prerequisite_ids: list[str] = Field(default_factory=list)
    status: ActionStatus = ActionStatus.proposed
    due_date: str | None = None
    priority: Severity = Severity.medium
    verification_criteria: str
    required_evidence_type: str
    evidence_refs: list[EvidenceRef] = Field(default_factory=list)


class Plan(Strict):
    revision: int
    snapshot_revision: int
    ordered_action_ids: list[str]
    blocked_action_ids: list[str]
    blocking_cycles: list[list[str]]
    content_hash: str
    unresolved: list[str]


# ---------- model proposal schemas (untrusted until validated) ----------
class EdgeProposal(Strict):
    src: str
    dst: str
    kind: EdgeKind
    rationale: str
    evidence_refs: list[EvidenceRef] = Field(default_factory=list)


class IntakeProposal(Strict):
    seed_entity_ids: list[str]
    new_edges: list[EdgeProposal]
    candidate_domains: list[str]
    missing_fields: list[str]


class ImpactProposal(Strict):
    label: str
    entity_id: str
    domain: str
    summary: str
    via_edge_id: str | None = None  # edge from parent impact (traversal) or None
    parent_entity_id: str | None = None
    status: ImpactStatus
    evidence_refs: list[EvidenceRef]
    assumption: str | None = None
    missing_info: list[str] = Field(default_factory=list)
    severity: Severity
    rationale: str
    origin_skill: str
    counterparty: str | None = None


class DiscoveryProposal(Strict):
    impacts: list[ImpactProposal]
    new_edges: list[EdgeProposal] = Field(default_factory=list)
    examined_without_support: list[str] = Field(default_factory=list)


class ActionProposal(Strict):
    id: str
    impact_ids: list[str]
    title: str
    responsible_role: str | None = None
    prerequisite_ids: list[str] = Field(default_factory=list)
    priority: Severity = Severity.medium
    due_date: str | None = None
    verification_criteria: str
    required_evidence_type: str


class PlanProposal(Strict):
    actions: list[ActionProposal]
    unresolved: list[str] = Field(default_factory=list)
