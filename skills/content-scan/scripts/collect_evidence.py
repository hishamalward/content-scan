#!/usr/bin/env python3
"""Collect bounded Git metadata for content-scan without changing repositories."""

from __future__ import annotations

import argparse
import fnmatch
import hashlib
import json
import re
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional


MODES = ("lessons", "opportunities")
SHARING = ("public", "private", "exclude")
DEFAULT_EXCLUDES = (
    ".env*",
    "**/.env*",
    "*.pem",
    "**/*.pem",
    "*.key",
    "**/*.key",
    "credentials/**",
    "**/credentials/**",
    "secrets/**",
    "**/secrets/**",
    "node_modules/**",
    "**/node_modules/**",
    "vendor/**",
    "**/vendor/**",
    ".git/**",
)
DOC_EXTENSIONS = {".md", ".mdx", ".rst", ".txt", ".adoc"}
DOC_NAME_MARKERS = ("plan", "status", "decision", "postmortem", "learn", "eval", "benchmark")
ID_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
MARKER_PATTERN = re.compile(r"(TODO|HACK)")
TEST_PATH_PATTERN = re.compile(
    r"(^|/)(tests?|specs?|__tests__)(/|$)"
    r"|(^|/)test_[^/]+$"
    r"|[._-](test|spec)\.[^/]+$",
    re.IGNORECASE,
)
# Commit bodies carry the reasoning that subjects omit, but they are unbounded.
MAX_BODY_CHARS = 1500
# A file changed by this many commits inside one window was hard to get right.
CHURN_THRESHOLD = 2
LOG_FORMAT = "%H%x1f%aI%x1f%s%x1f%b%x1e"


class CollectionError(RuntimeError):
    pass


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--config", type=Path, help="Path to .content-scan.json")
    source.add_argument("--repo", type=Path, help="Single repository for config-free preview")
    parser.add_argument("--sharing", choices=SHARING, default="private")
    parser.add_argument("--modes", nargs="+", choices=MODES, required=True)
    parser.add_argument("--output", type=Path, required=True)
    return parser.parse_args()


def read_json(path: Path) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise CollectionError(f"file not found: {path}") from exc
    except json.JSONDecodeError as exc:
        raise CollectionError(f"invalid JSON in {path}: {exc}") from exc
    if not isinstance(value, dict):
        raise CollectionError(f"expected a JSON object in {path}")
    return value


def resolve_path(value: str, base: Path) -> Path:
    path = Path(value).expanduser()
    return (base / path).resolve() if not path.is_absolute() else path.resolve()


def require_string_list(value: Any, label: str) -> list[str]:
    if value is None:
        return []
    if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
        raise CollectionError(f"{label} must be an array of strings")
    return value


def load_settings(args: argparse.Namespace) -> dict[str, Any]:
    if args.config:
        config_path = args.config.expanduser().resolve()
        data = read_json(config_path)
        if data.get("version") != 1:
            raise CollectionError("configuration version must be 1")
        base = config_path.parent
        first_run_days = data.get("firstRunDays", 14)
        if not isinstance(first_run_days, int) or first_run_days < 1:
            raise CollectionError("firstRunDays must be a positive integer")
        raw_repos = data.get("repos")
        if not isinstance(raw_repos, list) or not raw_repos:
            raise CollectionError("repos must be a non-empty array")

        global_excludes = require_string_list(data.get("excludePaths"), "excludePaths")
        content_pool_value = data.get("contentPool")
        if content_pool_value is not None and not isinstance(content_pool_value, str):
            raise CollectionError("contentPool must be a string or null")
        drafts = require_string_list(data.get("drafts"), "drafts")
        pillars = require_string_list(data.get("pillars"), "pillars")
        repos: list[dict[str, Any]] = []
        seen_ids: set[str] = set()
        for index, raw in enumerate(raw_repos):
            if not isinstance(raw, dict):
                raise CollectionError(f"repos[{index}] must be an object")
            repo_id = raw.get("id")
            path_value = raw.get("path")
            sharing = raw.get("sharing", "private")
            if not isinstance(repo_id, str) or not ID_PATTERN.fullmatch(repo_id):
                raise CollectionError(f"repos[{index}].id must use letters, digits, dot, underscore, or hyphen")
            if repo_id in seen_ids:
                raise CollectionError(f"duplicate repo id: {repo_id}")
            if not isinstance(path_value, str) or not path_value:
                raise CollectionError(f"repos[{index}].path must be a non-empty string")
            if sharing not in SHARING:
                raise CollectionError(f"repos[{index}].sharing must be public, private, or exclude")
            improvements = raw.get("improvements")
            if improvements is not None and not isinstance(improvements, str):
                raise CollectionError(f"repos[{index}].improvements must be a string or null")
            repo_path = resolve_path(path_value, base)
            seen_ids.add(repo_id)
            repos.append(
                {
                    "id": repo_id,
                    "path": repo_path,
                    "sharing": sharing,
                    "improvements": resolve_path(improvements, repo_path)
                    if improvements
                    else None,
                    "excludePaths": global_excludes
                    + require_string_list(raw.get("excludePaths"), f"repos[{index}].excludePaths"),
                }
            )

        state_value = data.get("stateFile", ".content-scan-state.json")
        if not isinstance(state_value, str) or not state_value:
            raise CollectionError("stateFile must be a non-empty string")
        state_path = resolve_path(state_value, base)
        state = read_json(state_path) if state_path.exists() else {"version": 1, "repos": {}}
        if state.get("version") != 1 or not isinstance(state.get("repos", {}), dict):
            raise CollectionError(f"invalid content-scan state file: {state_path}")

        return {
            "configPath": config_path,
            "configSha256": hashlib.sha256(config_path.read_bytes()).hexdigest(),
            "statePath": state_path,
            "state": state,
            "firstRunDays": first_run_days,
            "contentPool": resolve_path(content_pool_value, base) if content_pool_value else None,
            "drafts": [resolve_path(path, base) for path in drafts],
            "pillars": pillars,
            "repos": repos,
        }

    repo_path = args.repo.expanduser().resolve()
    return {
        "configPath": None,
        "configSha256": None,
        "statePath": None,
        "state": {"version": 1, "repos": {}},
        "firstRunDays": 14,
        "contentPool": None,
        "drafts": [],
        "pillars": [],
        "repos": [
            {
                "id": repo_path.name or "current-repo",
                "path": repo_path,
                "sharing": args.sharing,
                "improvements": None,
                "excludePaths": [],
            }
        ],
    }


def git(repo: Path, *arguments: str, check: bool = True) -> subprocess.CompletedProcess[str]:
    result = subprocess.run(
        ["git", "-C", str(repo), "-c", "core.quotePath=false", *arguments],
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=False,
    )
    if check and result.returncode != 0:
        detail = result.stderr.strip() or result.stdout.strip() or "unknown git error"
        raise CollectionError(f"git {' '.join(arguments)} failed in {repo}: {detail}")
    return result


def is_excluded(path: str, patterns: list[str]) -> bool:
    normalized = path.replace("\\", "/")
    return any(fnmatch.fnmatchcase(normalized, pattern) for pattern in (*DEFAULT_EXCLUDES, *patterns))


def checkpoint_for(state: dict[str, Any], repo_id: str, mode: str) -> Optional[str]:
    repo_state = state.get("repos", {}).get(repo_id, {})
    if not isinstance(repo_state, dict):
        return None
    modes = repo_state.get("modes", {})
    if not isinstance(modes, dict) or not isinstance(modes.get(mode), dict):
        return None
    value = modes[mode].get("lastCommit")
    return value if isinstance(value, str) and value else None


def valid_checkpoint(repo: Path, checkpoint: str, head: str) -> bool:
    exists = git(repo, "cat-file", "-e", f"{checkpoint}^{{commit}}", check=False)
    if exists.returncode != 0:
        return False
    ancestor = git(repo, "merge-base", "--is-ancestor", checkpoint, head, check=False)
    return ancestor.returncode == 0


def parse_log(output: str) -> list[dict[str, str]]:
    """Parse newline-safe commit records, keeping a bounded body.

    Bodies hold the reasoning ("we tried X, it deadlocked because Y") that subjects
    drop, so they are worth carrying, but they span newlines. Records are separated
    by %x1e and fields by %x1f so neither survives a multi-line body.
    """
    commits: list[dict[str, str]] = []
    for record in output.split("\x1e"):
        record = record.strip("\n")
        if not record:
            continue
        parts = record.split("\x1f", 3)
        if len(parts) != 4:
            continue
        item = {"commit": parts[0], "authoredAt": parts[1], "subject": parts[2]}
        body = parts[3].strip()
        if body:
            item["body"] = (
                body[:MAX_BODY_CHARS] + "…[truncated]" if len(body) > MAX_BODY_CHARS else body
            )
        commits.append(item)
    return commits


def is_revert(commit: dict[str, str]) -> bool:
    return commit["subject"].startswith('Revert "') or "This reverts commit" in commit.get("body", "")


def is_test_path(path: str) -> bool:
    return bool(TEST_PATH_PATTERN.search(path))


def commits_for_window(
    repo: Path, checkpoint: Optional[str], head: str, days: int
) -> tuple[list[dict[str, str]], dict[str, Any]]:
    warning = None
    if checkpoint and valid_checkpoint(repo, checkpoint, head):
        arguments = ["log", "--reverse", f"--format={LOG_FORMAT}", f"{checkpoint}..{head}"]
        basis = "checkpoint"
    else:
        arguments = ["log", "--reverse", f"--format={LOG_FORMAT}", f"--since={days} days ago", head]
        basis = f"last-{days}-days"
        if checkpoint:
            warning = f"checkpoint {checkpoint} is missing or not an ancestor of HEAD; used {basis}"

    commits = parse_log(git(repo, *arguments).stdout)
    window = {
        "basis": basis,
        "checkpoint": checkpoint,
        "head": head,
        "commitCount": len(commits),
    }
    if warning:
        window["warning"] = warning
    return commits, window


def changed_files(repo: Path, commit: str, excludes: list[str]) -> list[dict[str, str]]:
    output = git(repo, "diff-tree", "--root", "--no-commit-id", "--name-status", "-r", "-M", commit).stdout
    files: list[dict[str, str]] = []
    for line in output.splitlines():
        parts = line.split("\t")
        if len(parts) < 2:
            continue
        status = parts[0]
        path = parts[-1]
        previous = parts[-2] if status.startswith(("R", "C")) and len(parts) >= 3 else None
        # A move out of an excluded location must not leak the excluded path either.
        if is_excluded(path, excludes) or (previous and is_excluded(previous, excludes)):
            continue
        item = {"status": status, "path": path}
        if previous:
            item["previousPath"] = previous
        files.append(item)
    return files


def marker_files(repo: Path, commit: str, excludes: list[str]) -> list[str]:
    """Report files where this commit *added* a TODO/HACK marker.

    The pickaxe alone matches removals too, so a commit that resolves a TODO would
    otherwise be recorded as introducing friction. Read the zero-context patch for
    the pickaxe-matched files and keep only genuinely added marker lines.
    """
    output = git(
        repo,
        "diff-tree",
        "--root",
        "--no-commit-id",
        "-r",
        "-p",
        "-U0",
        f"-G{MARKER_PATTERN.pattern}",
        commit,
    ).stdout
    found: set[str] = set()
    current: Optional[str] = None
    for line in output.splitlines():
        if line.startswith("+++ "):
            target = line[4:].strip()
            current = target[2:] if target.startswith("b/") else None
        elif line.startswith("+") and current and MARKER_PATTERN.search(line):
            found.add(current)
    return sorted(path for path in found if not is_excluded(path, excludes))


def is_document_candidate(path: str) -> bool:
    candidate = Path(path)
    lowered = candidate.name.lower()
    return (
        candidate.suffix.lower() in DOC_EXTENSIONS
        or candidate.name in {"CLAUDE.md", "AGENTS.md"}
        or any(marker in lowered for marker in DOC_NAME_MARKERS)
    )


def collect_repo(repo: dict[str, Any], settings: dict[str, Any], modes: list[str]) -> dict[str, Any]:
    base = {
        "id": repo["id"],
        "path": str(repo["path"]),
        "sharing": repo["sharing"],
        "improvements": str(repo["improvements"]) if repo["improvements"] else None,
    }
    if repo["sharing"] == "exclude":
        return {**base, "status": "excluded", "reason": "sharing classification is exclude"}
    if not repo["path"].is_dir():
        return {**base, "status": "error", "reason": "repository path is not an accessible directory"}
    if git(repo["path"], "rev-parse", "--is-inside-work-tree", check=False).stdout.strip() != "true":
        return {**base, "status": "error", "reason": "path is not a Git worktree"}

    try:
        head = git(repo["path"], "rev-parse", "HEAD").stdout.strip()
        branch = git(repo["path"], "branch", "--show-current").stdout.strip() or "DETACHED"
        windows: dict[str, Any] = {}
        combined: dict[str, dict[str, Any]] = {}
        for mode in modes:
            checkpoint = checkpoint_for(settings["state"], repo["id"], mode)
            commits, windows[mode] = commits_for_window(
                repo["path"], checkpoint, head, settings["firstRunDays"]
            )
            for commit in commits:
                item = combined.setdefault(commit["commit"], {**commit, "modes": []})
                item["modes"].append(mode)

        commits_out: list[dict[str, Any]] = []
        all_marker_files: set[str] = set()
        for item in combined.values():
            files = changed_files(repo["path"], item["commit"], repo["excludePaths"])
            markers = marker_files(repo["path"], item["commit"], repo["excludePaths"])
            all_marker_files.update(markers)
            paths = [file["path"] for file in files]
            entry = {
                **item,
                "modes": sorted(item["modes"]),
                "changedFiles": files,
                "documentCandidates": sorted(
                    path for path in paths if is_document_candidate(path)
                ),
                "frictionMarkerFiles": markers,
            }
            if is_revert(item):
                entry["revert"] = True
            # A fix landing with its regression test states the failure precisely.
            if any(is_test_path(path) for path in paths) and any(
                not is_test_path(path) for path in paths
            ):
                entry["sourceAndTestTogether"] = True
            commits_out.append(entry)

        commits_out.sort(key=lambda item: (item["authoredAt"], item["commit"]))

        # A file rewritten several times in one window was hard to get right, and the
        # later commits usually explain why the earlier ones were wrong.
        touched: dict[str, list[str]] = {}
        for entry in commits_out:
            for file in entry["changedFiles"]:
                touched.setdefault(file["path"], []).append(entry["commit"])
        churn_files = [
            {"path": path, "commits": commits}
            for path, commits in sorted(touched.items())
            if len(commits) >= CHURN_THRESHOLD
        ]

        return {
            **base,
            "status": "ok",
            "head": head,
            "branch": branch,
            "windows": windows,
            "commits": commits_out,
            "frictionMarkerFiles": sorted(all_marker_files),
            "churnFiles": churn_files,
            "revertCommits": [entry["commit"] for entry in commits_out if entry.get("revert")],
        }
    except CollectionError as exc:
        return {**base, "status": "error", "reason": str(exc)}


def write_json_atomic(path: Path, value: dict[str, Any]) -> None:
    path = path.expanduser().resolve()
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=path.parent, delete=False) as handle:
        json.dump(value, handle, indent=2)
        handle.write("\n")
        temporary = Path(handle.name)
    temporary.replace(path)


def main() -> int:
    try:
        args = parse_args()
        modes = list(dict.fromkeys(args.modes))
        settings = load_settings(args)
        generated_at = datetime.now(timezone.utc).isoformat()
        manifest = {
            "version": 1,
            "generatedAt": generated_at,
            "modes": modes,
            "config": {
                "path": str(settings["configPath"]) if settings["configPath"] else None,
                "sha256": settings["configSha256"],
                "stateFile": str(settings["statePath"]) if settings["statePath"] else None,
                "firstRunDays": settings["firstRunDays"],
                "contentPool": str(settings["contentPool"]) if settings["contentPool"] else None,
                "drafts": [str(path) for path in settings["drafts"]],
                "pillars": settings["pillars"],
            },
            "repos": [collect_repo(repo, settings, modes) for repo in settings["repos"]],
        }
        write_json_atomic(args.output, manifest)
        error_count = sum(repo["status"] == "error" for repo in manifest["repos"])
        print(f"Wrote evidence manifest for {len(manifest['repos'])} repo(s) to {args.output}")
        if error_count:
            print(f"Collection completed with {error_count} repo error(s)", file=sys.stderr)
        return 0
    except CollectionError as exc:
        print(f"content-scan: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
