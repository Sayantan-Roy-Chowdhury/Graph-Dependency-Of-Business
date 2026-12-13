"""Application service: assemble inputs, run the analysis graph, persist report files."""

from __future__ import annotations

import json
from dataclasses import asdict
from pathlib import Path
from typing import Any

from .config import PROJECT_ROOT, Settings
from .graph import Deps, build_analysis_graph
from .models_api import ModelAdapter, ModelClient, OfflineFakeModel
from .reports import build_report, to_markdown
from .skills import SkillRegistry
from .sources import load_change, load_snapshot, load_sources, safe_path


def run_analysis(
    profile: Path,
    change: Path,
    sources: Path,
    settings: Settings,
    adapter: ModelAdapter | None = None,
    allowed_roots: list[Path] | None = None,
) -> dict[str, Any]:
    roots = allowed_roots or [PROJECT_ROOT / "fixtures"]
    snap = load_snapshot(profile, roots)
    chg = load_change(change, roots)
    srcs = load_sources(sources, roots, snap.business_id)
    if adapter is None:
        if settings.provider != "offline-fake":
            raise ValueError("only the offline fake adapter is available before Milestone 3")
        adapter = OfflineFakeModel()
    client = ModelClient(adapter, settings.budgets.max_llm_calls)
    registry = SkillRegistry(settings.skills_dir, settings.budgets.max_skill_bytes)
    graph = build_analysis_graph(Deps(registry, client, settings.budgets))
    case_id = f"{chg.id}-r{snap.revision}"
    state = graph.invoke(
        {
            "case_id": case_id,
            "snapshot": snap.model_dump(mode="json"),
            "change": chg.model_dump(mode="json"),
            "sources": {k: v.model_dump(mode="json") for k, v in srcs.items()},
            "errors": [],
            "notes": [],
        },
        config={"recursion_limit": settings.budgets.recursion_limit},
    )
    return build_report(state, [asdict(c) for c in client.log], adapter.name)


def save_report(report: dict[str, Any], data_dir: Path) -> Path:
    out = data_dir / "cases" / report["case_id"]
    out.mkdir(parents=True, exist_ok=True)
    (out / "report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    (out / "report.md").write_text(to_markdown(report), encoding="utf-8")
    return out


def load_report(case_id: str, data_dir: Path) -> dict[str, Any]:
    path = safe_path(data_dir / "cases" / case_id / "report.json", [data_dir])
    return json.loads(path.read_text(encoding="utf-8"))
