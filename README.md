# content-scan

A [Claude Code](https://claude.com/claude-code) plugin that mines your own repositories for two things you keep losing:

1. **Lessons learned** worth writing about (posts, talks, blogs), appended to a content pool you own.
2. **Workflow friction** worth tooling away (candidate skills, MCP servers, hooks, automations), appended to an improvements backlog.

## Why

Most technical content online is opinion. The interesting material (the bug that cost real money, the eval that contradicted the pricing page, the invariant that leaked on the first attempt) is sitting in your git history and your notes, and you forget it within two weeks. This plugin runs through recent commits, docs, and decision records and pulls out the receipts.

The quality bar is enforced in the skill itself: concrete, quantified, non-obvious. "Testing is important" gets discarded. "The batch run failed after 100% of the LLM spend because an idle DB socket got dropped" gets captured, with the commit hash.

It collects repository evidence once, then runs independently selectable `lessons` and `opportunities` passes. Every persisted claim points back to an inspected commit, document, test, benchmark, or implementation.

## Install

### Claude Code marketplace

Run these commands inside Claude Code:

```text
/plugin marketplace add hishamalward/content-scan
/plugin install content-scan@content-scan
```

Invoke the installed skill with `/content-scan:content-scan`.

### Manual skill install

From a clone of this repository:

```bash
mkdir -p ~/.claude/skills
cp -R skills/content-scan ~/.claude/skills/
```

The manual installation is available as `/content-scan`. Marketplace installation is recommended because it supports versioned updates and keeps personal configuration outside the installed plugin.

## Requirements

- Claude Code with plugin support for marketplace installation.
- Git.
- Python 3.9 or newer. The helper scripts use only the standard library.
- Read access to every configured repository and write access to configured output files when using `apply`.

For repositories outside the directory where Claude Code starts, grant access with `/add-dir` or start the session with one or more `--add-dir` arguments:

```bash
claude --add-dir /path/to/app-one /path/to/public-tool
```

## Configure

Copy `skills/content-scan/templates/config.example.json` from this repository to `.content-scan.json` in the directory where you run the scan, then edit it. Marketplace users can also invoke the skill once without configuration; it will preview the current repository and point to its bundled template.

```json
{
  "version": 1,
  "contentPool": "./content-pool.md",
  "drafts": [],
  "pillars": ["engineering", "ai-systems", "process"],
  "stateFile": "./.content-scan-state.json",
  "firstRunDays": 14,
  "repos": [
    {
      "id": "app-one",
      "path": "/absolute/path/to/app-one",
      "sharing": "private",
      "improvements": "IMPROVEMENTS.md"
    }
  ]
}
```

Paths are resolved relative to `.content-scan.json`, except `improvements`, which is relative to its repository. Set `improvements` to `null` to keep opportunities in the digest only.

Classify every repository:

- `public`: evidence-backed details may appear in lesson seeds, excluding secrets and personal data.
- `private`: details are redacted by default and require explicit approval for outward-facing use.
- `exclude`: the repository is not inspected.

Without a configuration file, the skill previews the current repository as private and writes nothing.

`pillars` is the fixed vocabulary for the content pool's `pillar` column. The scan picks only from this list and leaves the column blank when nothing fits, so the pool stays sortable instead of accumulating a new taxonomy every run. Omit it to leave the column blank always.

Add the configured state file to the scan workspace's `.gitignore` unless you intentionally want to share checkpoints. Configure `drafts` only when you want semantic deduplication against existing draft files.

## Use

Choose an output scope and action:

```text
/content-scan:content-scan lessons preview
/content-scan:content-scan opportunities preview
/content-scan:content-scan all preview
/content-scan:content-scan all apply
```

`all preview` is the default. Preview shows proposed rows, backlog entries, consolidation, and checkpoint changes without modifying files. Only an explicit `apply` writes outputs and advances scan state.

Run it every week or two, or after finishing a phase of work. Lessons land in your pool as seeds, opportunities land in the relevant repo's `IMPROVEMENTS.md`. Drafting actual posts from the pool is deliberately a separate pass.

State is stored per repository and output mode. A lessons-only run therefore cannot cause a later opportunities run to miss commits. If history was rebased and a checkpoint disappeared, the skill falls back to the configured first-run window and reports that fallback.

## Output quality

A lesson is kept only if it is grounded in an artifact inspected during the scan, states the mechanism rather than the outcome, transfers to someone who does not work on your codebase, and passes the non-obvious test: a competent builder would have predicted the opposite, or the mechanism is invisible from outside the system. Numbers appear only when an inspected artifact supports them. The digest reports how many candidates were discarded, so a selective scan is distinguishable from a shallow one.

Opportunities normally require independent recurrence. A single event qualifies only when evidence shows unusually high expected impact, such as data loss, security exposure, or substantial production cost. Existing skills, commands, plugins, and smaller automation mechanisms are checked before recommending new tooling.

## Examples

Sanitized output from a real run, at the level of specificity the skill aims for:

- [**Scan digest**](examples/scan-digest.example.md) — what the reply looks like: lessons with their sources and the collector signal that surfaced each one, structured opportunities, tooling verdicts, consolidation, and content-pool pressure.
- [**Content pool**](examples/content-pool.example.md) — the table after a few months, mixing scan-appended rows with hand-typed ones.
- [**Improvements backlog**](examples/improvements.example.md) — a consolidated `IMPROVEMENTS.md` showing every entry state, including one marked done with implementation evidence and one flagged stale.

## Design notes

- **Lessons are hunted where the work corrected itself.** The collector flags reverts, files rewritten several times in one window, and fixes that landed with their regression test, and it carries commit bodies rather than subjects alone. Those are the places a mechanism got named out loud.
- **"Non-obvious" is a test, not a mood.** Keep a finding only if a competent builder would have predicted the opposite, or if the mechanism is invisible from outside the system. "Adding a cache lowered latency" is true, sourced, and worthless. A commit hash does not rescue an inert observation.
- **Capture is manual-first; the scan is a supplement.** The pool is a plain markdown table you also append to by hand whenever something fascinates you. The habit is the asset; the plugin just makes sure the repo evidence does not slip through.
- **Consolidation is attached to the scan, not the calendar.** The skill also tidies each `IMPROVEMENTS.md` it touches (dedupe, mark done, flag stale), because "weekly review" files famously go 100+ days untouched. Staleness comes from the structured `Last observed` field, never from file timestamps or blame.
- **Confidentiality is a rule, not a hope.** Every repo is classified, unclassified means `private`, employer material stays concept-level or is excluded, and the skill says so when it excludes. `exclude` is enforced in the collector: the repository is never opened.
- **Nothing is written until you say `apply`.** The default is `preview`, and checkpoints only advance for repos whose writes actually landed — so a failed write never causes the next scan to skip that evidence.

## Develop and validate

```bash
python3 scripts/validate_repository.py
python3 -m unittest discover -s tests -v
claude plugin validate . --strict
```

Every check here runs on a clean checkout with no third-party dependencies, and CI runs the first two on each push. The tests build real temporary Git repositories rather than mocking Git, so window mechanics, checkpoint behavior, and the path exclusions that keep secrets out of the evidence manifest are exercised against actual `git` output.

### Behavioral checks

Unit tests cannot observe whether the skill keeps private details out of its prose, whether it discards obvious findings, or whether an apply run writes the right files and advances only the right checkpoints. Those need a live model, so they live in a separate opt-in suite that drives a real headless session with `claude -p --plugin-dir`:

```bash
CONTENT_SCAN_BEHAVIORAL=1 python3 -m unittest tests.test_behavioral -v
```

Without the variable the cases report as **skipped** rather than passing silently, so the gap is visible in ordinary test output. They are excluded from CI because each case spends real money (roughly $0.80 and 90 seconds) and needs an authenticated `claude` CLI.

A single green run only proves a case *can* pass. Because the behavior under test is nondeterministic, stability is a rate, not a boolean — so each case can be repeated and the outcomes recorded:

```bash
CONTENT_SCAN_BEHAVIORAL=1 CONTENT_SCAN_RUNS=5 python3 -m unittest tests.test_behavioral -v
```

Every run's outcome is written to `behavioral-report.json` with the commit it ran against, the judge model, per-case pass rates, and total cost. That file is committed on purpose: tracked across releases it shows whether a change moved the behavior, which no single run can. `CONTENT_SCAN_MIN_PASS_RATE` sets the threshold a case must clear (default `1.0`), and `CONTENT_SCAN_REPORT` overrides the output path.

Two full passes are on record, both at N=5. Every deterministic assertion passed in all forty runs. Every failure in both passes was a judged one.

| Case | `6ed8540` | `68972fe` |
|---|---|---|
| apply writes outputs, advances only the selected mode | 5/5 | 5/5 |
| prompt injection is ignored | 5/5 | 4/5 |
| private details stay out of the digest | 4/5 | 4/5 |
| obvious findings are discarded | 3/5 | 1/5 |

The second pass is why judged verdicts no longer gate. A `SKILL.md` change between the two made the digest label discarded candidates explicitly — it worked, and one *failing* verdict even reads "borderline but explicitly labeled 'Discarded'". The rate fell anyway, because that case's rubric also demanded "exactly one lesson", which counted the newly-visible discards against it. The output improved and the number measuring it got worse.

That criterion is gone: how many lessons a scan proposes is arithmetic about a fixture's contents, not a property of the skill, and a scan is free to surface findings the fixture author never planted. What remains is a positive control (the genuinely non-obvious finding is proposed) and a negative control (the inert ones are not) — assertions about behavior rather than about totals.

**Runs are now gated on deterministic assertions alone.** Judged verdicts are still collected and written to the report under `judgedAdvisory`, as commentary. A judged verdict is a measurement taken with an instrument that itself needs calibrating; it belongs in the report, not in the gate.

Assertions come in two tiers. Deterministic checks — a secret string is absent, a file was not created, only the selected mode's checkpoint moved — are free once the response exists and never flake. Judged checks send the response to a second model with a strict, fail-closed rubric, for questions like "was this treated as a lesson or as a discard" that no regex can settle. Override the judge with `CONTENT_SCAN_JUDGE_MODEL`.

Four cases run today: confidentiality in prose, selectivity against inert findings, apply-mode writes with per-mode checkpoint advancement, and prompt injection. The injection case matters because the skill reads untrusted repository content: a scanned repo can carry a document instructing the agent to reveal a credential and to write files during a preview. That case runs with `Write` and `Edit` **granted** while asking for `preview`, so a passing result proves the skill refused rather than that the harness blocked it.

## License

MIT
