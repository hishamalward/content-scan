# Improvements

Sanitized example of a repository's `IMPROVEMENTS.md` after several scans have consolidated it. It shows the states an entry moves through: proposed, accepted, done with implementation evidence, rejected with a reason, and an open item flagged stale.

Use this backlog for recurring or high-impact workflow friction. Keep the structured fields so content-scan can consolidate entries without guessing from prose or file timestamps.

### Build a deterministic dashboard generator
- Status: proposed
- First seen: 2026-07-18
- Last observed: 2026-08-02
- Friction: `dashboard.html` claims to be a generated view, but regenerating it is an LLM re-authoring pass that drifts every time.
- Evidence: app-one@f613245 · dashboard.html (prose-only sync churned 148 added / 49 removed HTML lines against 116 changed Markdown lines, including unprompted CSS refactoring); app-one@9f4a118 · README.md:18 ("never edit directly")
- Pattern: hand-maintained generated artifact
- Recommendation: script — read the three Markdown sources, render HTML through a fixed template, produce zero unrelated churn on prose-only changes
- Effort: evening
- Recurs: every content sync

### Detect blank kill-gates before they go stale
- Status: accepted
- First seen: 2026-06-30
- Last observed: 2026-08-02
- Friction: Kill-gates are written with an empty condition and never filled in, so they pass silently forever.
- Evidence: app-one@3c1de92 · src/gates.ts:44 (gate blank 24h after being written); app-one@a70b118 · src/gates.ts:61 (second blank gate, unrelated feature); analytics@d4e0177 · src/guard.py:12
- Pattern: missing gate
- Recommendation: script — grep for gate declarations with an empty or constant-true condition, fail CI on match
- Effort: hour
- Recurs: roughly monthly

### Re-link the deploy source after any account rename
- Status: done
- First seen: 2026-07-29
- Last observed: 2026-08-02
- Friction: A username rename left the deploy platform pointing at the old org; pushes succeeded and no deploy ran for three days.
- Evidence: app-one@081e8cf · docs/deploy.md:18 — high-impact exception (three days of stale production build, no failure signal)
- Pattern: manual sync
- Recommendation: script — assert the configured deploy remote matches `git remote get-url origin`, run in CI
- Implemented by: app-one@6f72f4a · .github/workflows/deploy.yml:19
- Effort: hour
- Recurs: once, on rename

### Wrap the local eval runner in a skill
- Status: rejected
- First seen: 2026-05-11
- Last observed: 2026-06-02
- Friction: Running the eval suite takes four commands in a fixed order.
- Evidence: analytics@8b21f04 · docs/evals.md:7; analytics@1cc93de · Makefile:31
- Pattern: copy-paste ritual
- Recommendation: USE `make evals` — the Makefile target already sequences all four commands; the friction was not knowing it existed
- Effort: hour
- Recurs: every eval run

### Normalize generated cache keys
- Status: proposed
- First seen: 2026-03-02
- Last observed: 2026-04-14
- Friction: Cache keys embed an absolute checkout path, so identical inputs miss the cache on every CI runner.
- Evidence: analytics@24a3c11 · docs/cache.md:9; analytics@5f1ab30 · ci/cache.py:27
- Pattern: hand-maintained generated artifact
- Recommendation: script — derive keys from repository-relative paths and content hashes
- Effort: hour
- Recurs: every CI checkout
- Note: flagged stale on 2026-08-02 — `Last observed` is 110 days old; keep or kill.
