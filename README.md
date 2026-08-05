# content-scan

A Claude Code plugin that turns recent repository history into two things worth keeping:

1. Evidence-backed lessons for posts, talks, and blogs.
2. Recurring or high-impact workflow friction for an improvements backlog.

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

State is stored per repository and output mode. A lessons-only run therefore cannot cause a later opportunities run to miss commits. If history was rebased and a checkpoint disappeared, the skill falls back to the configured first-run window and reports that fallback.

## Output quality

Lessons must be concrete, evidence-backed, non-obvious, and useful to builders. Numbers are included only when an inspected artifact supports them. Generic advice is discarded.

Opportunities normally require independent recurrence. A single event qualifies only when evidence shows unusually high expected impact, such as data loss, security exposure, or substantial production cost. Existing skills, commands, plugins, and smaller automation mechanisms are checked before recommending new tooling.

See [the sanitized example digest](examples/scan-digest.example.md) for the intended level of specificity.

## Develop and validate

```bash
python3 scripts/validate_repository.py
python3 -m unittest discover -s tests -v
claude plugin validate . --strict
claude plugin eval . --scaffold --allow-tools Bash Read Grep Glob --judge-model sonnet
```

The `evals/` directory contains fresh-session cases for first-run behavior, repeat-scan deduplication, and confidentiality boundaries.

## License

MIT
