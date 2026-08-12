#!/usr/bin/env python3
"""Validate content-scan's portable files without third-party dependencies."""

from __future__ import annotations

import ast
import json
import re
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SKILL_DIR = ROOT / "skills" / "content-scan"
REQUIRED_FILES = (
    ROOT / ".claude-plugin" / "plugin.json",
    ROOT / ".claude-plugin" / "marketplace.json",
    SKILL_DIR / "SKILL.md",
    SKILL_DIR / "references" / "evidence-and-output.md",
    SKILL_DIR / "templates" / "config.example.json",
    SKILL_DIR / "templates" / "content-pool.md",
    SKILL_DIR / "templates" / "improvements.md",
    SKILL_DIR / "scripts" / "collect_evidence.py",
    SKILL_DIR / "scripts" / "advance_state.py",
    ROOT / "evals" / "first-run" / "case.yaml",
    ROOT / "evals" / "repeat-scan" / "case.yaml",
    ROOT / "evals" / "confidentiality" / "case.yaml",
    ROOT / "evals" / "lesson-selectivity" / "case.yaml",
    ROOT / "examples" / "scan-digest.example.md",
    ROOT / "examples" / "content-pool.example.md",
    ROOT / "examples" / "improvements.example.md",
)
IMPROVEMENT_FIELDS = (
    "Status:",
    "First seen:",
    "Last observed:",
    "Friction:",
    "Evidence:",
    "Pattern:",
    "Recommendation:",
    "Effort:",
    "Recurs:",
)


def fail(message: str) -> None:
    raise ValueError(message)


def load_json(path: Path) -> dict:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        fail(f"{path.relative_to(ROOT)} must contain a JSON object")
    return value


def validate_skill() -> None:
    text = (SKILL_DIR / "SKILL.md").read_text(encoding="utf-8")
    match = re.match(r"^---\n(.*?)\n---\n", text, re.DOTALL)
    if not match:
        fail("SKILL.md is missing YAML frontmatter")
    frontmatter = match.group(1)
    required_fragments = (
        "name: content-scan",
        "description:",
        "disable-model-invocation: true",
        "argument-hint:",
    )
    for fragment in required_fragments:
        if fragment not in frontmatter:
            fail(f"SKILL.md frontmatter is missing {fragment!r}")
    if len(text.splitlines()) >= 500:
        fail("SKILL.md must remain under 500 lines")

    for link in re.findall(r"\[[^]]+\]\(([^)]+)\)", text):
        if "://" not in link and not (SKILL_DIR / link).is_file():
            fail(f"SKILL.md has a broken relative link: {link}")


def validate_manifests() -> None:
    plugin = load_json(ROOT / ".claude-plugin" / "plugin.json")
    marketplace = load_json(ROOT / ".claude-plugin" / "marketplace.json")
    if plugin.get("name") != "content-scan":
        fail("plugin name must be content-scan")
    if not re.fullmatch(r"\d+\.\d+\.\d+", str(plugin.get("version", ""))):
        fail("plugin version must be semantic x.y.z")
    plugins = marketplace.get("plugins")
    if not isinstance(plugins, list) or len(plugins) != 1:
        fail("marketplace must contain exactly one plugin entry")
    entry = plugins[0]
    if entry.get("name") != plugin["name"] or entry.get("version") != plugin["version"]:
        fail("marketplace plugin name/version must match plugin.json")
    if entry.get("source") != "./":
        fail("same-repository marketplace source must be ./")


def validate_config_template() -> None:
    config = load_json(SKILL_DIR / "templates" / "config.example.json")
    if config.get("version") != 1:
        fail("config template version must be 1")
    repos = config.get("repos")
    if not isinstance(repos, list) or not repos:
        fail("config template must include at least one repo")
    ids = [repo.get("id") for repo in repos]
    if len(ids) != len(set(ids)):
        fail("config template repo ids must be unique")
    if any(repo.get("sharing") not in {"public", "private", "exclude"} for repo in repos):
        fail("config template repos need valid sharing classifications")
    pillars = config.get("pillars")
    if not isinstance(pillars, list) or not all(isinstance(item, str) and item for item in pillars):
        fail("config template pillars must be an array of non-empty strings")


def validate_evals() -> None:
    for case in sorted((ROOT / "evals").glob("*/case.yaml")):
        scaffold = case.parent / "scaffold.sh"
        if not scaffold.is_file():
            fail(f"eval case {case.parent.name} is missing scaffold.sh")
        text = case.read_text(encoding="utf-8")
        if "scaffold_script:" not in text:
            fail(f"eval case {case.parent.name} does not reference its scaffold script")
        if "graders:" not in text:
            fail(f"eval case {case.parent.name} has no graders")


def validate_examples() -> None:
    """Keep the published examples honest about the current schema and vocabulary."""
    improvements = (ROOT / "examples" / "improvements.example.md").read_text(encoding="utf-8")
    for field in IMPROVEMENT_FIELDS:
        if field not in improvements:
            fail(f"improvements example is missing the {field!r} field")

    allowed_pillars = set(load_json(SKILL_DIR / "templates" / "config.example.json")["pillars"])
    allowed_statuses = {"seed", "drafted", "posted", "retired"}
    pool = ROOT / "examples" / "content-pool.example.md"
    rows = 0
    for line in pool.read_text(encoding="utf-8").splitlines():
        if not line.startswith("|"):
            continue
        cells = [cell.strip() for cell in line.split("|")[1:-1]]
        if len(cells) != 6 or cells[0] in {"#", ""} or set(cells[0]) <= {"-"}:
            continue
        rows += 1
        pillar, status = cells[2], cells[4]
        if pillar and pillar not in allowed_pillars:
            fail(f"content pool example uses pillar {pillar!r} outside the configured vocabulary")
        if status not in allowed_statuses:
            fail(f"content pool example uses unknown status {status!r}")
    if not rows:
        fail("content pool example has no data rows")

    digest = ROOT / "examples" / "scan-digest.example.md"
    validate_relative_links(digest, digest.parent)
    validate_relative_links(ROOT / "README.md", ROOT)


def validate_relative_links(source: Path, base: Path) -> None:
    text = source.read_text(encoding="utf-8")
    for link in re.findall(r"\[[^]]+\]\(([^)]+)\)", text):
        target = link.split("#", 1)[0]
        if not target or "://" in target:
            continue
        if not (base / target).exists():
            fail(f"{source.relative_to(ROOT)} has a broken relative link: {link}")


def validate_python() -> None:
    for path in (SKILL_DIR / "scripts").glob("*.py"):
        ast.parse(path.read_text(encoding="utf-8"), filename=str(path))


def main() -> int:
    try:
        for path in REQUIRED_FILES:
            if not path.is_file():
                fail(f"missing required file: {path.relative_to(ROOT)}")
        validate_skill()
        validate_manifests()
        validate_config_template()
        validate_evals()
        validate_examples()
        validate_python()
        print("Repository validation passed")
        return 0
    except (OSError, ValueError, json.JSONDecodeError, SyntaxError) as exc:
        print(f"Repository validation failed: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
