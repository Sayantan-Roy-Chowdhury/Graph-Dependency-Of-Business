"""Configuration: data locations and analysis budgets."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_SKILLS_DIR = PROJECT_ROOT / "skills"
DEFAULT_FIXTURE_DIR = PROJECT_ROOT / "fixtures" / "catering"


@dataclass(frozen=True)
class Budgets:
    max_discovery_rounds: int = 3
    max_depth: int = 4
    max_impacts: int = 50
    max_questions: int = 8
    max_plan_revisions: int = 2
    max_llm_calls: int = 12
    max_skill_bytes: int = 16_000
    max_excerpt_chars: int = 400
    recursion_limit: int = 50


@dataclass(frozen=True)
class Settings:
    data_dir: Path = field(
        default_factory=lambda: Path(os.environ.get("CHANGEGRAPH_DATA_DIR", ".changegraph"))
    )
    skills_dir: Path = DEFAULT_SKILLS_DIR
    budgets: Budgets = field(default_factory=Budgets)
    provider: str = field(
        default_factory=lambda: os.environ.get("CHANGEGRAPH_MODEL_PROVIDER", "offline-fake")
    )
