from __future__ import annotations

import os
import shutil
from pathlib import Path

import pytest

from changegraph.config import PROJECT_ROOT, Settings
from changegraph.models_api import OfflineFakeModel
from changegraph.skills import SkillError, SkillRegistry, route_domain_skills
from conftest import run

SKILLS = PROJECT_ROOT / "skills"


def _copy(tmp_path: Path) -> Path:
    dst = tmp_path / "skills"
    shutil.copytree(SKILLS, dst)
    return dst


def test_catalog_lists_all_runtime_skills():
    reg = SkillRegistry(SKILLS)
    assert len(reg.catalog) == 11
    assert all(m.version == "0.1.0" for m in reg.catalog.values())
    assert ".claude" not in str(reg.root)


def test_routing_is_deterministic_and_registry_bound():
    reg = SkillRegistry(SKILLS)
    chosen = route_domain_skills("Start offering Friday evening off-site catering", reg)
    assert chosen == ["insurance-contracts", "operations-suppliers", "regulatory-review"]
    assert route_domain_skills("repaint the sign", reg) == []


def test_name_must_match_folder(tmp_path):
    root = _copy(tmp_path)
    p = root / "plan-critique" / "SKILL.md"
    p.write_text(p.read_text().replace("name: plan-critique", "name: something-else"))
    with pytest.raises(SkillError):
        SkillRegistry(root)


def test_missing_frontmatter_and_oversize(tmp_path):
    root = _copy(tmp_path)
    (root / "plan-critique" / "SKILL.md").write_text("no frontmatter")
    with pytest.raises(SkillError):
        SkillRegistry(root)
    root2 = _copy(tmp_path / "b")
    with pytest.raises(SkillError):
        SkillRegistry(root2, max_bytes=100)


def test_symlink_escape_rejected(tmp_path):
    root = _copy(tmp_path)
    outside = tmp_path / "evil"
    outside.mkdir()
    (outside / "SKILL.md").write_text("---\nname: evil\ndescription: x\n---\nbody")
    os.symlink(outside, root / "evil")
    with pytest.raises(SkillError):
        SkillRegistry(root)


def _messages(fake: OfflineFakeModel) -> str:
    return "\n".join(m["content"] for r in fake.received for m in r["messages"])


def test_selected_bodies_reach_adapter_and_unselected_absent(settings):
    fake = OfflineFakeModel()
    run(settings, adapter=fake)
    text = _messages(fake)
    reg = SkillRegistry(SKILLS)
    for name in (
        "impact-discovery",
        "evidence-assessment",
        "action-planning",
        "operations-suppliers",
        "regulatory-review",
        "insurance-contracts",
        "change-intake",
    ):
        assert reg.load(name).body.strip() in text, name
    for name in ("finance-capacity", "completion-verification", "plan-critique"):
        assert reg.load(name).body.strip() not in text, name
    # skills are in the trusted system message, data in the untrusted user message
    discover = next(r for r in fake.received if r["task"] == "discover")
    assert "<skill name=" in discover["messages"][0]["content"]
    assert "<untrusted_data>" in discover["messages"][1]["content"]
    assert "<skill name=" not in discover["messages"][1]["content"]


def test_body_change_alters_adapter_input_and_hash(tmp_path):
    root = _copy(tmp_path)
    p = root / "operations-suppliers" / "SKILL.md"
    p.write_text(p.read_text() + "\n6. MARKER-CHANGED-PROCEDURE\n")
    fake = OfflineFakeModel()
    rep = run(Settings(data_dir=tmp_path / "d", skills_dir=root), adapter=fake)
    assert "MARKER-CHANGED-PROCEDURE" in _messages(fake)
    new_hash = SkillRegistry(root).load("operations-suppliers").sha256
    assert new_hash != SkillRegistry(SKILLS).load("operations-suppliers").sha256
    ops = [i for i in rep["impacts"] if i["origin_skill"] == "operations-suppliers"]
    assert ops and all(i["skill_hash"] == new_hash for i in ops)


def test_removing_domain_skill_removes_its_impacts(tmp_path):
    root = _copy(tmp_path)
    shutil.rmtree(root / "regulatory-review")
    rep = run(Settings(data_dir=tmp_path / "d", skills_dir=root))
    assert not [i for i in rep["impacts"] if i["origin_skill"] == "regulatory-review"]
    assert [i for i in rep["impacts"] if i["origin_skill"] == "insurance-contracts"]
