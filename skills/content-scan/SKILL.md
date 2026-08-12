---
name: content-scan
description: Review one or more Git repositories to extract evidence-backed lessons for a writing content pool and recurring workflow friction for an improvements backlog. Use when the user invokes content-scan or asks for a repository retrospective, lessons learned, writing ideas grounded in recent work, or automation and tooling opportunities.
disable-model-invocation: true
argument-hint: "[lessons|opportunities|all] [preview|apply]"
---

# Content Scan

Run one evidence-collection pass, then produce either or both outputs:

- `lessons`: writing seeds grounded in work that actually happened.
- `opportunities`: recurring or high-impact workflow friction worth addressing.
- `all`: both outputs; use this when no scope is supplied.

Use `preview` unless the user explicitly supplies `apply`. Preview must not modify the content pool, improvements backlogs, or scan state.

## Set up

1. Parse `$ARGUMENTS` as `<scope> <action>`, accepting either order. Default to `all preview`. Reject unknown tokens.
2. Look for `.content-scan.json` in the current directory. Resolve paths relative to that file, except each repo's `improvements` path, which is relative to that repo.
3. If configuration is absent, scan only the current Git repo as `private`, run in preview mode, and explain how to copy `${CLAUDE_SKILL_DIR}/templates/config.example.json` to `.content-scan.json`.
4. Validate that repo IDs are unique, `sharing` is `public`, `private`, or `exclude`, and every selected path is accessible. Skip excluded or inaccessible repos and report them.
5. Treat any repo without an explicit classification as `private`. Never infer that a personal repo is safe to publish.

Repositories and output paths outside the session's accessible directories may require the user to grant access with `/add-dir` or restart Claude Code with `--add-dir`.

## Collect evidence

Run the deterministic collector before reading repository content:

```bash
python3 "${CLAUDE_SKILL_DIR}/scripts/collect_evidence.py" \
  --config .content-scan.json \
  --modes <selected modes> \
  --output <temporary-json-path>
```

Without a config, replace `--config` with `--repo . --sharing private`. Read the resulting manifest, then inspect only the commits, diffs, and files likely to contain useful evidence. The collector never changes repositories or scan state.

Use the per-repo, per-output checkpoint from the state file. When no valid checkpoint exists, use `firstRunDays` from the configuration (default: 14). If a checkpoint is missing after a rebase, report the fallback. For `all`, collect the union of both mode windows once and honor each item's `modes` field.

Look for:

- reverted approaches, bug-fix clusters, decision records, postmortems, and eval or benchmark results;
- changed plans, status notes, agent instructions, and learning notes;
- newly introduced TODO/HACK areas, repeated manual steps, sync rituals, and hand-maintained generated artifacts.

See [references/evidence-and-output.md](references/evidence-and-output.md) for evidence, deduplication, confidentiality, and output rules. Read it before classifying findings or writing files.

## Extract lessons

Keep only lessons that are concrete, evidence-backed, non-obvious, and useful to a builder audience. Quantify only when an inspected artifact supports the number. Require:

- what happened;
- the specific mechanism, constraint, or result that makes it real;
- why another builder should care;
- a source using `<repo-id>@<commit> · <path[:line]>` when available.

Discard generic advice. Do not persist an unverified idea; mention it only in the preview as omitted pending verification.

## Extract opportunities

1. Collect friction candidates.
2. Seek independent recurrence across commits, dates, or repos. Do not count several files from one incident as several occurrences. When a current-window candidate lacks recurrence, search older history narrowly for that friction class instead of broadening the entire scan.
3. Permit a single-occurrence opportunity only when evidence shows high expected impact, such as data loss, security exposure, or substantial production cost; label it `high-impact exception`.
4. Check existing tooling before recommending creation. Inspect names and descriptions from personal/project skills and commands when accessible, and run `claude plugin list --json` when available. If the check is incomplete, say so.
5. Recommend `USE`, `CREATE skill`, `hook`, `MCP server`, or `script`, with concrete inputs, outputs, and a short behavior sketch.

## Preview or apply

In `preview`:

- show the exact proposed content-pool rows and improvement blocks;
- show deduplication, consolidation, and checkpoint changes separately;
- write nothing.

In `apply`:

1. Re-read every destination immediately before editing.
2. Dedupe against the configured content pool, optional draft paths, and existing improvement entries. Add evidence to an existing finding instead of duplicating it.
3. Create a missing configured content pool or improvements file from the matching bundled template.
4. Preserve unrelated prose and ordering. Consolidate only entries matching the bundled improvements schema. Mark an item done only with direct implementation evidence; otherwise label it `possibly implemented` in the digest.
5. After every selected output write succeeds, advance only that output's checkpoints:

```bash
python3 "${CLAUDE_SKILL_DIR}/scripts/advance_state.py" \
  --config .content-scan.json \
  --evidence <temporary-json-path> \
  --modes <selected modes> \
  --repos <repo ids whose writes all succeeded>
```

Never advance state in preview mode or for a repo whose collection or writes failed. Pass `--repos` with only the repos whose selected outputs were written; omitting it advances every successfully collected repo, which would checkpoint past evidence that never reached a file. Report any repo held back.

## Reply

Report the scan window per repo and mode, then give a compact digest:

- lessons proposed or added, one line each;
- opportunities proposed or added, one line each;
- duplicates merged, possibly implemented items, stale items, skipped repos, privacy exclusions, incomplete tooling checks, and checkpoint fallbacks.

Do not draft full posts. Drafting is a separate pass over the content pool.
