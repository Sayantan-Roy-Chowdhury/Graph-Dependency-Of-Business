from __future__ import annotations

from pathlib import Path

import pytest

from changegraph.config import DEFAULT_FIXTURE_DIR, PROJECT_ROOT, Settings
from changegraph.service import run_analysis

FIX = DEFAULT_FIXTURE_DIR


def run(settings: Settings, adapter=None, roots=None, fixture_dir: Path = FIX):
    return run_analysis(
        fixture_dir / "business.json",
        fixture_dir / "change.json",
        fixture_dir / "sources.json",
        settings,
        adapter=adapter,
        allowed_roots=roots,
    )


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    return Settings(data_dir=tmp_path / "data", skills_dir=PROJECT_ROOT / "skills")


@pytest.fixture
def report(settings: Settings):
    return run(settings)
