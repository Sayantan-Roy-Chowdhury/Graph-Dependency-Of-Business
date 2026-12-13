from __future__ import annotations

import pytest

from changegraph.config import PROJECT_ROOT
from changegraph.models import EvidenceRef
from changegraph.sources import BoundaryError, CitationError, load_sources, safe_path, validate_ref
from conftest import FIX

ROOTS = [PROJECT_ROOT / "fixtures"]


@pytest.fixture
def srcs():
    return load_sources(FIX / "sources.json", ROOTS, "synthetic-restaurant")


def _ref(**kw):
    base = {
        "source_id": "s-staff",
        "excerpt": "The shift lead must be present whenever the main kitchen is in use.",
        "start": 0,
        "end": 67,
    }
    base.update(kw)
    return EvidenceRef(**base)


def test_valid_and_hashes(srcs):
    validate_ref(_ref(), srcs, "synthetic-restaurant")
    assert all(len(s.sha256) == 64 and s.synthetic for s in srcs.values())


@pytest.mark.parametrize(
    "kw",
    [
        {"source_id": "s-nope"},
        {"excerpt": "The shift lead may be absent whenever the main kitchen is in use.."},
        {"start": 1, "end": 68},
        {"start": 5, "end": 2},
        {"start": 0, "end": 10_000},
        {"excerpt": None},
    ],
)
def test_invalid_citations_rejected(srcs, kw):
    with pytest.raises(CitationError):
        validate_ref(_ref(**kw), srcs, "synthetic-restaurant")


def test_cross_business_rejected(srcs):
    with pytest.raises(CitationError):
        validate_ref(_ref(), srcs, "another-business")


def test_path_boundaries():
    with pytest.raises(BoundaryError):
        safe_path(PROJECT_ROOT / "fixtures" / ".." / "evals" / "gold" / "catering.json", ROOTS)
    with pytest.raises(BoundaryError):
        safe_path(PROJECT_ROOT / "evals" / "gold" / "catering.json", [PROJECT_ROOT])
    assert safe_path(FIX / "change.json", ROOTS).name == "change.json"
