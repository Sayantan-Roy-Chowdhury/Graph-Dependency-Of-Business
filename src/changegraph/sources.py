"""Read-only, allowlisted loading of fixtures and sources plus exact citation checks.

Source text is untrusted data: it is never interpreted as instructions.
"""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Any

from .models import BusinessEdge, BusinessSnapshot, ChangeRequest, EdgeStatus, EvidenceRef, Source


class BoundaryError(ValueError):
    """Raised when a path or record falls outside allowed boundaries."""


class CitationError(ValueError):
    pass


def safe_path(path: Path, allowed_roots: list[Path]) -> Path:
    """Resolve path and require it to sit inside an allowed root (no traversal/symlink escape)."""
    resolved = path.resolve()
    for root in allowed_roots:
        if resolved.is_relative_to(root.resolve()):
            if "evals" in resolved.relative_to(root.resolve()).parts:
                raise BoundaryError("evaluation files are not readable by the runtime")
            return resolved
    raise BoundaryError(f"path outside allowed roots: {path}")


def _read_json(path: Path, allowed_roots: list[Path]) -> Any:
    return json.loads(safe_path(path, allowed_roots).read_text(encoding="utf-8"))


def load_snapshot(path: Path, allowed_roots: list[Path]) -> BusinessSnapshot:
    raw = _read_json(path, allowed_roots)
    edges = []
    for e in raw.get("edges", []):
        refs = [
            EvidenceRef(source_id=s, claim_scope="profile edge") for s in e.get("source_ids", [])
        ]
        edges.append(
            BusinessEdge(
                id=e["id"],
                src=e["src"],
                dst=e["dst"],
                kind=e["kind"],
                evidence_refs=refs,
                status=EdgeStatus.profile,
            )
        )
    raw = {**raw, "edges": edges}
    snap = BusinessSnapshot.model_validate(raw)
    ids = {en.id for en in snap.entities}
    if len(ids) != len(snap.entities):
        raise ValueError("duplicate entity ids in snapshot")
    for edge in snap.edges:
        if edge.src not in ids or edge.dst not in ids:
            raise ValueError(f"edge {edge.id} references unknown entity")
    return snap


def load_change(path: Path, allowed_roots: list[Path]) -> ChangeRequest:
    return ChangeRequest.model_validate(_read_json(path, allowed_roots))


def load_sources(path: Path, allowed_roots: list[Path], business_id: str) -> dict[str, Source]:
    out: dict[str, Source] = {}
    for item in _read_json(path, allowed_roots):
        text = item["text"]
        src = Source(
            id=item["id"],
            business_id=business_id,
            origin=item["origin"],
            title=item["title"],
            authority=item["authority"],
            synthetic=bool(item.get("synthetic", False)),
            captured_at=item["captured_at"],
            effective_date=item.get("effective_date"),
            sha256=hashlib.sha256(text.encode("utf-8")).hexdigest(),
            text=text,
        )
        if src.id in out:
            raise ValueError(f"duplicate source id {src.id}")
        out[src.id] = src
    return out


_SENTENCE = re.compile(r"[^.!?]+[.!?]")


def sentences(text: str) -> list[tuple[int, int, str]]:
    """Return (start, end, sentence) with exact character offsets into text."""
    out = []
    for m in _SENTENCE.finditer(text):
        raw = m.group(0)
        lead = len(raw) - len(raw.lstrip())
        start = m.start() + lead
        out.append((start, m.end(), text[start : m.end()]))
    return out


def validate_ref(
    ref: EvidenceRef, sources: dict[str, Source], business_id: str, max_chars: int = 400
) -> None:
    """Deterministic citation check: source exists, same business, exact excerpt at locator.

    This proves the quotation is real, not that it entails the claim.
    """
    src = sources.get(ref.source_id)
    if src is None:
        raise CitationError(f"unknown source {ref.source_id!r}")
    if src.business_id != business_id:
        raise CitationError(f"source {ref.source_id} belongs to another business")
    if ref.excerpt is None:
        raise CitationError("excerpt required for factual claim")
    if ref.start is None or ref.end is None or not (0 <= ref.start < ref.end <= len(src.text)):
        raise CitationError(f"invalid locator for {ref.source_id}")
    if ref.end - ref.start > max_chars:
        raise CitationError("excerpt exceeds size limit")
    if src.text[ref.start : ref.end] != ref.excerpt:
        raise CitationError(f"excerpt does not match {ref.source_id}[{ref.start}:{ref.end}]")
