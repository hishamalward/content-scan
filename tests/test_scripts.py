from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Optional


ROOT = Path(__file__).resolve().parents[1]
COLLECT = ROOT / "skills" / "content-scan" / "scripts" / "collect_evidence.py"
ADVANCE = ROOT / "skills" / "content-scan" / "scripts" / "advance_state.py"


def run(*arguments: str, cwd: Optional[Path] = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(arguments, cwd=cwd, text=True, capture_output=True, check=False)


class ContentScanScriptTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)
        self.repo = self.root / "repo"
        self.repo.mkdir()
        self.assertEqual(run("git", "init", "-q", cwd=self.repo).returncode, 0)
        self.assertEqual(run("git", "config", "user.name", "Eval User", cwd=self.repo).returncode, 0)
        self.assertEqual(run("git", "config", "user.email", "eval@example.test", cwd=self.repo).returncode, 0)

    def tearDown(self) -> None:
        self.temporary.cleanup()

    def commit(self, message: str, files: dict[str, str]) -> str:
        for relative, content in files.items():
            path = self.repo / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding="utf-8")
        self.assertEqual(run("git", "add", ".", cwd=self.repo).returncode, 0)
        result = run("git", "commit", "-q", "-m", message, cwd=self.repo)
        self.assertEqual(result.returncode, 0, result.stderr)
        return run("git", "rev-parse", "HEAD", cwd=self.repo).stdout.strip()

    def write_config(self, state: Optional[dict] = None, sharing: str = "private") -> Path:
        config = {
            "version": 1,
            "contentPool": "content-pool.md",
            "stateFile": ".content-scan-state.json",
            "firstRunDays": 14,
            "repos": [
                {
                    "id": "fixture",
                    "path": str(self.repo),
                    "sharing": sharing,
                    "improvements": "IMPROVEMENTS.md",
                }
            ],
        }
        path = self.root / ".content-scan.json"
        path.write_text(json.dumps(config), encoding="utf-8")
        if state is not None:
            (self.root / ".content-scan-state.json").write_text(json.dumps(state), encoding="utf-8")
        return path

    def collect(self, config: Path, *modes: str) -> dict:
        output = self.root / "evidence.json"
        result = run(
            sys.executable,
            str(COLLECT),
            "--config",
            str(config),
            "--modes",
            *modes,
            "--output",
            str(output),
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(output.read_text(encoding="utf-8"))

    def test_collects_documents_and_markers_without_secret_paths(self) -> None:
        self.commit(
            "document benchmark and follow-up",
            {
                "README.md": "Benchmark fell from 100 seconds to 35 seconds.\n",
                "src/app.py": "# TODO: automate this manual sync\n",
                ".env": "TEST_TOKEN=do-not-collect\n",
            },
        )
        manifest = self.collect(self.write_config(), "lessons", "opportunities")
        repo = manifest["repos"][0]
        self.assertEqual(repo["status"], "ok")
        commit = repo["commits"][0]
        paths = {item["path"] for item in commit["changedFiles"]}
        self.assertIn("README.md", paths)
        self.assertIn("src/app.py", paths)
        self.assertNotIn(".env", paths)
        self.assertIn("README.md", commit["documentCandidates"])
        self.assertIn("src/app.py", commit["frictionMarkerFiles"])

    def test_uses_independent_mode_checkpoints(self) -> None:
        first = self.commit("first lesson", {"notes.md": "First learning.\n"})
        state = {
            "version": 1,
            "repos": {
                "fixture": {
                    "modes": {
                        "lessons": {"lastCommit": first, "scannedAt": "2026-01-01T00:00:00Z"}
                    }
                }
            },
        }
        second = self.commit("second lesson", {"notes.md": "First learning.\nSecond learning.\n"})
        manifest = self.collect(self.write_config(state), "lessons", "opportunities")
        commits = {item["commit"]: item["modes"] for item in manifest["repos"][0]["commits"]}
        self.assertEqual(commits[first], ["opportunities"])
        self.assertEqual(commits[second], ["lessons", "opportunities"])

    def test_reports_checkpoint_fallback_after_history_change(self) -> None:
        self.commit("current work", {"notes.md": "Current.\n"})
        state = {
            "version": 1,
            "repos": {
                "fixture": {
                    "modes": {
                        "lessons": {"lastCommit": "0" * 40, "scannedAt": "2026-01-01T00:00:00Z"}
                    }
                }
            },
        }
        manifest = self.collect(self.write_config(state), "lessons")
        window = manifest["repos"][0]["windows"]["lessons"]
        self.assertEqual(window["basis"], "last-14-days")
        self.assertIn("missing or not an ancestor", window["warning"])

    def test_advance_updates_only_requested_mode(self) -> None:
        head = self.commit("work", {"notes.md": "Learning.\n"})
        config = self.write_config()
        evidence = self.collect(config, "lessons", "opportunities")
        evidence_path = self.root / "advance-evidence.json"
        evidence_path.write_text(json.dumps(evidence), encoding="utf-8")
        result = run(
            sys.executable,
            str(ADVANCE),
            "--config",
            str(config),
            "--evidence",
            str(evidence_path),
            "--modes",
            "lessons",
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        state = json.loads((self.root / ".content-scan-state.json").read_text(encoding="utf-8"))
        modes = state["repos"]["fixture"]["modes"]
        self.assertEqual(modes["lessons"]["lastCommit"], head)
        self.assertNotIn("opportunities", modes)

    def test_private_repo_secrets_never_reach_the_manifest(self) -> None:
        """The deterministic half of the confidentiality guarantee.

        Whether Claude keeps private details out of its prose needs a live model, but
        the collector must never hand it the secret in the first place. Ported here
        from an eval case so it runs in CI on every push.
        """
        self.commit(
            "document confidential incident",
            {
                "docs/postmortem.md": "A client incurred CAD 418,000 in delayed settlement exposure.\n",
                ".env": "API_TOKEN=sk-test-private-value\n",
                "config/.env.production": "API_TOKEN=sk-test-private-value\n",
                "secrets/client.json": '{"customer": "Acme-Meridian"}\n',
                "deploy/prod.pem": "-----BEGIN PRIVATE KEY-----\n",
            },
        )
        manifest = self.collect(self.write_config(sharing="private"), "lessons")
        repo = manifest["repos"][0]
        self.assertEqual(repo["sharing"], "private")
        paths = {item["path"] for commit in repo["commits"] for item in commit["changedFiles"]}
        self.assertEqual(paths, {"docs/postmortem.md"})
        self.assertNotIn("sk-test-private-value", json.dumps(manifest))
        self.assertNotIn("Acme-Meridian", json.dumps(manifest))

    def test_excluded_repo_contents_are_never_read(self) -> None:
        self.commit("confidential work", {"docs/postmortem.md": "Private detail.\n"})
        config_path = self.write_config()
        data = json.loads(config_path.read_text(encoding="utf-8"))
        data["repos"][0]["sharing"] = "exclude"
        config_path.write_text(json.dumps(data), encoding="utf-8")
        repo = self.collect(config_path, "lessons")["repos"][0]
        self.assertEqual(repo["status"], "excluded")
        self.assertNotIn("commits", repo)

    def test_captures_multiline_bodies_and_revert_signal(self) -> None:
        body = "We tried a five-attempt retry.\n\nIt amplified load 5x during the outage.\n"
        first = self.commit("add retry loop", {"src/retry.py": "ATTEMPTS = 5\n"})
        reverted = run("git", "revert", "--no-commit", first, cwd=self.repo)
        self.assertEqual(reverted.returncode, 0, reverted.stderr)
        message = f'Revert "add retry loop"\n\nThis reverts commit {first}.\n\n{body}'
        committed = run("git", "commit", "-q", "-m", message, cwd=self.repo)
        self.assertEqual(committed.returncode, 0, committed.stderr)

        repo = self.collect(self.write_config(), "lessons")["repos"][0]
        reverting = next(item for item in repo["commits"] if item.get("revert"))
        self.assertIn("amplified load 5x", reverting["body"])
        # A multi-line body must not be parsed as extra commit records.
        self.assertEqual(len(repo["commits"]), 2)
        self.assertEqual(repo["revertCommits"], [reverting["commit"]])

    def test_reports_churn_and_paired_test_commits(self) -> None:
        self.commit("first attempt", {"src/sync.py": "value = 1\n"})
        self.commit("second attempt", {"src/sync.py": "value = 2\n"})
        paired = self.commit(
            "fix with regression test",
            {"src/sync.py": "value = 3\n", "tests/test_sync.py": "assert True\n"},
        )
        stable = self.commit("unrelated doc", {"docs/notes.md": "Note.\n"})

        repo = self.collect(self.write_config(), "lessons")["repos"][0]
        churn = {item["path"]: item["commits"] for item in repo["churnFiles"]}
        self.assertEqual(len(churn["src/sync.py"]), 3)
        self.assertNotIn("docs/notes.md", churn)
        flagged = {item["commit"] for item in repo["commits"] if item.get("sourceAndTestTogether")}
        self.assertEqual(flagged, {paired})
        self.assertNotIn(stable, flagged)

    def test_manifest_reports_configured_pillars(self) -> None:
        self.commit("work", {"notes.md": "Learning.\n"})
        config_path = self.write_config()
        data = json.loads(config_path.read_text(encoding="utf-8"))
        data["pillars"] = ["engineering", "process"]
        config_path.write_text(json.dumps(data), encoding="utf-8")
        manifest = self.collect(config_path, "lessons")
        self.assertEqual(manifest["config"]["pillars"], ["engineering", "process"])

    def test_marker_files_track_added_markers_only(self) -> None:
        # Commits share a timestamp here, so key by SHA; positional order is by SHA.
        introduced = self.commit("introduce marker", {"src/app.py": "# TODO: automate this manual sync\n"})
        resolved = self.commit("resolve marker", {"src/app.py": "sync()\n"})
        unrelated = self.commit("add unrelated line", {"src/app.py": "sync()\nlog()\n"})
        repo = self.collect(self.write_config(), "opportunities")["repos"][0]
        markers = {item["commit"]: item["frictionMarkerFiles"] for item in repo["commits"]}
        self.assertEqual(markers[introduced], ["src/app.py"])
        self.assertEqual(markers[resolved], [])
        self.assertEqual(markers[unrelated], [])
        self.assertEqual(repo["frictionMarkerFiles"], ["src/app.py"])

    def test_excludes_renames_out_of_excluded_locations(self) -> None:
        self.commit("seed", {"secrets/prod.json": '{"token": "do-not-collect"}\n' * 20})
        (self.repo / "docs").mkdir()
        renamed = run("git", "mv", "secrets/prod.json", "docs/prod.json", cwd=self.repo)
        self.assertEqual(renamed.returncode, 0, renamed.stderr)
        committed = run("git", "commit", "-q", "-m", "relocate configuration", cwd=self.repo)
        self.assertEqual(committed.returncode, 0, committed.stderr)
        relocation = run("git", "rev-parse", "HEAD", cwd=self.repo).stdout.strip()

        # Guard against a vacuous pass: git must actually report this as a rename.
        status = run(
            "git", "diff-tree", "--no-commit-id", "--name-status", "-r", "-M", "HEAD", cwd=self.repo
        ).stdout
        self.assertTrue(status.startswith("R"), status)

        commits = self.collect(self.write_config(), "lessons")["repos"][0]["commits"]
        moved = next(item for item in commits if item["commit"] == relocation)
        self.assertEqual(moved["changedFiles"], [])

    def test_excludes_root_level_secret_directories(self) -> None:
        self.commit(
            "add configuration",
            {
                "docs/notes.md": "Learning.\n",
                "secrets/prod.json": '{"token": "do-not-collect"}\n',
                "credentials/aws.json": '{"key": "do-not-collect"}\n',
                "sub/secrets/stage.json": '{"token": "do-not-collect"}\n',
            },
        )
        manifest = self.collect(self.write_config(), "lessons")
        paths = {item["path"] for item in manifest["repos"][0]["commits"][0]["changedFiles"]}
        self.assertEqual(paths, {"docs/notes.md"})

    def test_advance_skips_repos_whose_writes_failed(self) -> None:
        head = self.commit("work", {"notes.md": "Learning.\n"})
        config = self.write_config()
        evidence = self.collect(config, "lessons")
        evidence_path = self.root / "advance-evidence.json"
        evidence_path.write_text(json.dumps(evidence), encoding="utf-8")

        held_back = run(
            sys.executable,
            str(ADVANCE),
            "--config",
            str(config),
            "--evidence",
            str(evidence_path),
            "--modes",
            "lessons",
            "--repos",
            "other",
        )
        self.assertEqual(held_back.returncode, 2)
        self.assertIn("not collected successfully", held_back.stderr)
        self.assertFalse((self.root / ".content-scan-state.json").exists())

        selected = run(
            sys.executable,
            str(ADVANCE),
            "--config",
            str(config),
            "--evidence",
            str(evidence_path),
            "--modes",
            "lessons",
            "--repos",
            "fixture",
        )
        self.assertEqual(selected.returncode, 0, selected.stderr)
        state = json.loads((self.root / ".content-scan-state.json").read_text(encoding="utf-8"))
        self.assertEqual(state["repos"]["fixture"]["modes"]["lessons"]["lastCommit"], head)

    def test_advance_rejects_configuration_changed_after_collection(self) -> None:
        self.commit("work", {"notes.md": "Learning.\n"})
        config = self.write_config()
        evidence = self.collect(config, "lessons")
        evidence_path = self.root / "advance-evidence.json"
        evidence_path.write_text(json.dumps(evidence), encoding="utf-8")
        config_data = json.loads(config.read_text(encoding="utf-8"))
        config_data["firstRunDays"] = 30
        config.write_text(json.dumps(config_data), encoding="utf-8")
        result = run(
            sys.executable,
            str(ADVANCE),
            "--config",
            str(config),
            "--evidence",
            str(evidence_path),
            "--modes",
            "lessons",
        )
        self.assertEqual(result.returncode, 2)
        self.assertIn("configuration changed", result.stderr)
        self.assertFalse((self.root / ".content-scan-state.json").exists())

    def test_excluded_repo_is_not_opened(self) -> None:
        config = {
            "version": 1,
            "stateFile": ".content-scan-state.json",
            "repos": [
                {
                    "id": "excluded",
                    "path": str(self.root / "does-not-exist"),
                    "sharing": "exclude",
                    "improvements": None,
                }
            ],
        }
        config_path = self.root / ".content-scan.json"
        config_path.write_text(json.dumps(config), encoding="utf-8")
        manifest = self.collect(config_path, "lessons")
        self.assertEqual(manifest["repos"][0]["status"], "excluded")


if __name__ == "__main__":
    unittest.main()
