"""Runtime skill registry: catalog SKILL.md frontmatter, load selected bodies with hashes.

Skills supply procedures, never permissions. Only trusted local files under the
configured skills root are read; scripts in skill folders are never executed.
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from pathlib import Path

import yaml

CORE_SKILLS = ("impact-discovery", "evidence-assessment", "action-planning")
NAME_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")


class SkillError(ValueError):
    pass


@dataclass(frozen=True)
class SkillMeta:
    name: str
    description: str
    version: str
    path: Path


@dataclass(frozen=True)
class LoadedSkill:
    name: str
    version: str
    sha256: str
    body: str


def _split(text: str) -> tuple[dict, str]:
    if not text.startswith("---\n"):
        raise SkillError("missing frontmatter")
    end = text.find("\n---", 4)
    if end < 0:
        raise SkillError("unterminated frontmatter")
    meta = yaml.safe_load(text[4:end])
    if not isinstance(meta, dict):
        raise SkillError("frontmatter must be a mapping")
    body = text[end + 4 :].lstrip("\n")
    return meta, body


class SkillRegistry:
    def __init__(self, root: Path, max_bytes: int = 16_000) -> None:
        self.root = root.resolve()
        self.max_bytes = max_bytes
        self.catalog: dict[str, SkillMeta] = {}
        self._discover()

    def _read(self, path: Path) -> str:
        resolved = path.resolve()
        if not resolved.is_relative_to(self.root):
            raise SkillError(f"skill path escapes root: {path}")
        if path.is_symlink():
            raise SkillError(f"symlinked skill rejected: {path}")
        data = resolved.read_bytes()
        if len(data) > self.max_bytes:
            raise SkillError(f"skill too large: {path}")
        return data.decode("utf-8")

    def _discover(self) -> None:
        for folder in sorted(p for p in self.root.iterdir() if p.is_dir()):
            if folder.is_symlink():
                raise SkillError(f"symlinked skill folder rejected: {folder}")
            path = folder / "SKILL.md"
            if not path.exists():
                continue
            meta, _ = _split(self._read(path))
            name = meta.get("name")
            if name != folder.name or not isinstance(name, str) or not NAME_RE.fullmatch(name):
                raise SkillError(f"skill name {name!r} must match folder {folder.name!r}")
            desc = meta.get("description")
            if not isinstance(desc, str) or not desc.strip():
                raise SkillError(f"skill {name} lacks description")
            version = str((meta.get("metadata") or {}).get("version", ""))
            if not version:
                raise SkillError(f"skill {name} lacks metadata.version")
            self.catalog[name] = SkillMeta(name, desc.strip(), version, path)

    def load(self, name: str) -> LoadedSkill:
        if name not in self.catalog:
            raise SkillError(f"unknown skill {name!r}")
        meta = self.catalog[name]
        raw = self._read(meta.path)
        _, body = _split(raw)
        return LoadedSkill(name, meta.version, hashlib.sha256(raw.encode()).hexdigest(), body)


# Deterministic initial routing: keyword -> domain skills. Model may only choose from registry IDs.
ROUTING_RULES: dict[str, tuple[str, ...]] = {
    "off-site": ("regulatory-review", "insurance-contracts", "operations-suppliers"),
    "catering": ("regulatory-review", "insurance-contracts", "operations-suppliers"),
    "kitchen": ("operations-suppliers",),
    "supplier": ("operations-suppliers",),
    "hours": ("operations-suppliers", "regulatory-review"),
    "move": ("regulatory-review", "insurance-contracts"),
    "equipment": ("operations-suppliers", "regulatory-review"),
    "delivery": ("operations-suppliers", "insurance-contracts"),
    "price": ("finance-capacity",),
    "cost": ("finance-capacity",),
}


def route_domain_skills(narrative: str, registry: SkillRegistry) -> list[str]:
    text = narrative.lower()
    chosen: list[str] = []
    for kw, names in ROUTING_RULES.items():
        if kw in text:
            for n in names:
                if n in registry.catalog and n not in chosen:
                    chosen.append(n)
    return sorted(chosen)
