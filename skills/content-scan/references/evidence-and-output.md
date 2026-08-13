# Evidence and output rules

## Evidence

- Trace every persisted claim to an artifact inspected during this scan.
- Prefer a repository ID plus full or short commit, file, and line: `app-one@b6a290f · src/reconcile.ts:81`.
- Use commit subjects only to find candidates. Inspect the relevant diff, document, test, benchmark, or implementation before making a claim.
- Separate independent occurrences by commit, date, or causal incident. Several files changed by one fix are one occurrence.
- Omit evidence that cannot be verified. Do not convert guesses into content-pool seeds.

## Confidentiality

Apply the configured classification before reading detailed content:

- `public`: retain evidence-backed details, while still excluding secrets and personal data.
- `private`: keep paths, names, metrics, code, and business details out of outward-facing lessons unless the user explicitly approves them. Use a redacted concept in the preview.
- `exclude`: do not inspect the repository.

Never reproduce credentials, tokens, `.env` contents, private keys, customer data, personal data, or secret values. If a relevant artifact appears sensitive, cite only the repo ID and redacted path category, exclude the content, and note the exclusion. Always ignore dependency trees, binary artifacts, and paths excluded by configuration.

## Lesson rows

Use the columns in `templates/content-pool.md`. Set:

- `status`: `seed`;
- `source`: `content-scan YYYY-MM-DD · <repo-id>@<commit> · <path[:line]>`;
- `idea`: the evidence-backed lesson, not a full post draft;
- `angle / hook`: why the mechanism or result matters to builders;
- `pillar`: one value from the configured `pillars` list, or blank when none fits.

Never invent a pillar outside the configured list. A pool where each run coins its own categories cannot be sorted or filtered, which is the only reason the column exists.

Match semantically against existing pool rows and configured drafts. When a match exists, enrich its source or angle rather than adding a row. Preserve retired rows and never renumber existing rows unnecessarily.

The scan writes `seed` and never any later status; promotion to `drafted` or `posted` is the user's. Because nothing else revisits the pool, report the count of `seed` rows dated 60 or more days ago in the digest, and leave those rows untouched.

## The non-obvious test

This is the condition that does the discarding, so apply it explicitly rather than by feel. A finding is non-obvious when a competent builder would have predicted the opposite, or when the mechanism is invisible from outside the system.

- Fails: "adding a cache lowered latency", "the retry made the flaky test pass", "the tests caught a regression before release". Each is true, sourced, and teaches nothing the reader did not already assume.
- Passes: "the anchor only advanced on rounds that booked at least one event, so a zero-booking round permanently under-counted", "all three false positives came from the fuzzy-only bucket; the LLM-confirmed bucket was 100% clean". Each contradicts the default expectation or exposes a mechanism no outside observer could infer.

An inert finding does not become a lesson by acquiring a commit hash. Discard it and count it in the digest.

## Improvement blocks

Use the schema in `templates/improvements.md`:

```markdown
### <short imperative name>
- Status: proposed | accepted | in-progress | done | rejected
- First seen: YYYY-MM-DD
- Last observed: YYYY-MM-DD
- Friction: <what keeps happening>
- Evidence: <2+ independent occurrences, or one labeled high-impact exception>
- Pattern: manual sync | repeated lookup | missing gate | copy-paste ritual | hand-maintained generated artifact | other
- Recommendation: USE <tool> | CREATE skill <name> | hook | MCP server | script — <inputs, outputs, behavior>
- Effort: hour | evening | weekend | larger
- Recurs: <observed frequency>
```

Merge semantic duplicates and retain all independent evidence. Update `Last observed` only when the current scan finds another occurrence. Flag an open item as stale only when its structured `Last observed` date is at least 60 days old. Do not infer staleness from Git blame or file modification time.

Mark `done` only when a commit, file, command, or installed tool directly implements the recommendation; attach that evidence. If implementation is merely plausible, leave the entry unchanged and report `possibly implemented` in the digest.

## Tooling verdicts

- Use `USE` only after confirming the existing tool's name and description cover the friction.
- Use `CREATE` only when recurrence or a labeled high-impact exception justifies maintenance cost.
- Prefer the smallest sufficient mechanism: existing command, then script or hook, then skill, then MCP server when an external service integration is actually required.
- Record `tooling inventory incomplete` when installed skills, commands, or plugins cannot be inspected.
