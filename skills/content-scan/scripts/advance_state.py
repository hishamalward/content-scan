#!/usr/bin/env python3
"""Advance content-scan checkpoints after all requested writes succeed."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import tempfile
from pathlib import Path
from typing import Any


MODES = ("lessons", "opportunities")


class StateError(RuntimeError):
    pass


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--evidence", type=Path, required=True)
    parser.add_argument("--modes", nargs="+", choices=MODES, required=True)
    parser.add_argument(
        "--repos",
        nargs="+",
        metavar="ID",
        help="Advance only these repo ids; omit to advance every successfully collected repo",
    )
    return parser.parse_args()


def read_object(path: Path) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise StateError(f"file not found: {path}") from exc
    except json.JSONDecodeError as exc:
        raise StateError(f"invalid JSON in {path}: {exc}") from exc
    if not isinstance(value, dict):
        raise StateError(f"expected a JSON object in {path}")
    return value


def resolve_path(value: str, base: Path) -> Path:
    path = Path(value).expanduser()
    return (base / path).resolve() if not path.is_absolute() else path.resolve()


def write_json_atomic(path: Path, value: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=path.parent, delete=False) as handle:
        json.dump(value, handle, indent=2, sort_keys=True)
        handle.write("\n")
        temporary = Path(handle.name)
    temporary.replace(path)


def main() -> int:
    try:
        args = parse_args()
        config_path = args.config.expanduser().resolve()
        evidence_path = args.evidence.expanduser().resolve()
        config = read_object(config_path)
        evidence = read_object(evidence_path)
        if config.get("version") != 1 or evidence.get("version") != 1:
            raise StateError("configuration and evidence versions must be 1")
        recorded_config = evidence.get("config", {}).get("path")
        if recorded_config != str(config_path):
            raise StateError("evidence was collected from a different configuration")
        recorded_hash = evidence.get("config", {}).get("sha256")
        current_hash = hashlib.sha256(config_path.read_bytes()).hexdigest()
        if recorded_hash != current_hash:
            raise StateError("configuration changed after evidence collection; collect again")

        selected_modes = list(dict.fromkeys(args.modes))
        collected_modes = evidence.get("modes")
        if not isinstance(collected_modes, list) or not set(selected_modes).issubset(collected_modes):
            raise StateError("cannot advance a mode that was not collected")

        state_value = config.get("stateFile", ".content-scan-state.json")
        if not isinstance(state_value, str) or not state_value:
            raise StateError("stateFile must be a non-empty string")
        state_path = resolve_path(state_value, config_path.parent)
        state = read_object(state_path) if state_path.exists() else {"version": 1, "repos": {}}
        if state.get("version") != 1 or not isinstance(state.get("repos", {}), dict):
            raise StateError(f"invalid content-scan state file: {state_path}")

        eligible = {
            repo["id"]
            for repo in evidence.get("repos", [])
            if isinstance(repo, dict)
            and isinstance(repo.get("id"), str)
            and repo.get("status") == "ok"
            and repo.get("head")
        }
        selected = eligible
        if args.repos is not None:
            requested = set(dict.fromkeys(args.repos))
            unknown = sorted(requested - eligible)
            if unknown:
                raise StateError(
                    "cannot advance repos that were not collected successfully: " + ", ".join(unknown)
                )
            selected = requested

        advanced = 0
        for repo in evidence.get("repos", []):
            if not isinstance(repo, dict):
                continue
            repo_id = repo.get("id")
            if repo_id not in selected:
                continue
            repo_state = state["repos"].setdefault(repo_id, {})
            repo_state["path"] = repo.get("path")
            repo_state["branch"] = repo.get("branch")
            mode_state = repo_state.setdefault("modes", {})
            for mode in selected_modes:
                mode_state[mode] = {
                    "lastCommit": repo["head"],
                    "scannedAt": evidence.get("generatedAt"),
                }
                advanced += 1

        if not advanced:
            raise StateError("no successful repository checkpoints were eligible to advance")
        write_json_atomic(state_path, state)
        print(f"Advanced {advanced} checkpoint(s) in {state_path}")
        return 0
    except StateError as exc:
        print(f"content-scan: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
