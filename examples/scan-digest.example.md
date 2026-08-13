# Example scan digest

Sanitized output from a real `all apply` run across two repositories. Repository IDs, paths, and commit hashes are replaced; the findings, numbers, and verdicts are the ones the scan actually produced.

The companion artifacts this run wrote are [`content-pool.example.md`](content-pool.example.md) and [`improvements.example.md`](improvements.example.md).

---

**Mode** `all apply` · **Repos** 2 · **Windows** `app-one` 9f4a118..34f68d0 · `analytics` 24a3c11..6f72f4a

## Lessons — 8 added, 14 discarded

Three of the eight, each traced to the artifact it came from. `Signal` names the collector field that surfaced the candidate.

**1. Push-to-deploy died silently after a GitHub username rename.**
The deploy platform's linkage still pointed at the old org while the git remote had moved. Nothing failed loudly: pushes succeeded, no deploy ran, and the site served a three-day-old build until merge day exposed it. One CLI re-link fixed the source connection and triggered a deploy.
`process` · `app-one@081e8cf`, `app-one@6f72f4a` · `docs/deploy.md:18` · Signal `churnFiles`

**2. A reconciliation fix shipped with a reviewer-caught bug in the fix itself.**
The anchor advanced only on rounds that booked at least one event, so a zero-booking round permanently under-counted — the deficit was carried forward and never reconciled. Storing `{counts, at}` instead of a bare count map made the anchor independent of whether the round did anything.
`engineering` · `analytics@b6a290f` · `src/reconcile.ts:81`, `analytics@64edb32` · `tests/reconcile.test.ts:114` · Signal `sourceAndTestTogether`

**3. In a two-stage rescue cascade, every false positive came from the cheap stage.**
Fuzzy match first, LLM only on the ambiguous remainder: 82 records flagged out of 449 rejects, 3 false positives on founder review. All 3 came from the fuzzy-only bucket; the LLM-confirmed bucket was 100% clean. The expensive stage was not the risk.
`ai-systems` · `analytics@34f68d0` · `evals/rescue-summary.md:9` · Signal `documentCandidates`

**Discarded — 14.** Eleven failed the non-obvious test: a cache lowered p50 latency, a dependency upgrade closed advisories, added tests caught a regression. All true, all sourced, none worth a reader's time. Three failed grounding: the commit subject asserted a speedup no inspected artifact measured, so they are noted here and not written to the pool.

## Opportunities — 3 proposed, 1 shown in full

### Build a deterministic dashboard generator

- Status: proposed
- First seen: 2026-07-18
- Last observed: 2026-08-02
- Friction: `dashboard.html` claims to be a generated view, but regenerating it is an LLM re-authoring pass that drifts every time.
- Evidence: `app-one@f613245` · `dashboard.html` — a prose-only sync churned 148 added / 49 removed HTML lines against 116 changed lines across all Markdown sources, including unprompted CSS refactoring; `app-one@9f4a118` · `README.md:18` — "never edit directly".
- Pattern: hand-maintained generated artifact
- Recommendation: script — read the three Markdown sources, render HTML through a fixed template, produce zero unrelated churn on prose-only changes.
- Effort: evening
- Recurs: every content sync

**Other verdicts this run**

| Candidate | Verdict | Reasoning |
|---|---|---|
| Permission allowlist audit | `USE /fewer-permission-prompts` | Already installed; its description covers the friction exactly. |
| Blank kill-gate detector | `CREATE script` | A gate went stale within 24h of being written. Grep-level check, no skill needed. |
| Stale-view detector | Not built | Zero observed drift once the generator entry existed. Folded in rather than tracked separately. |

Tooling inventory complete: personal skills, project commands, and `claude plugin list --json` all readable this run.

## Consolidation

- 1 item marked `done` with implementation evidence (`app-one@6f72f4a` implements the re-link check).
- 2 near-duplicate entries merged, both sets of evidence retained.
- 8 open items whose `Last observed` date is 100+ days old flagged for a keep/kill call. Not edited.
- Checkpoints advanced for both modes in both repos.

## Content pool pressure

23 rows still at `seed` with a source date 60+ days old. Oldest three:

1. Idle DB socket dropped mid-batch after full LLM spend (2026-03-04)
2. Eval results contradicted the published rate limit (2026-03-19)
3. Retry budget shared across tenants starved the smallest one (2026-04-02)

Drafting is a separate pass; these rows were not modified.
