# Example scan digest (sanitized real output, v3 format)

> Mode: all apply. Scan windows: app-one lessons/opportunities `9f4a118..34f68d0`; analytics lessons/opportunities `24a3c11..6f72f4a`.
>
> **Lessons added to pool (8). Each cites its artifacts; three shown:**
> 1. Push-to-deploy silently died after a GitHub username rename: the deploy platform's linkage still pointed at the old org while the remote moved; 3 days stale before merge day exposed it. One CLI re-link fixed source and triggered a deploy (`app-one@081e8cf`, `app-one@6f72f4a` · `docs/deploy.md:18`).
> 2. A reconciliation fix shipped with a reviewer-caught bug: the anchor only advanced on rounds that booked at least one event, so a zero-booking round permanently under-counted. Fix: store `{counts, at}`, not a bare count map (`analytics@b6a290f` · `src/reconcile.ts:81`, `analytics@64edb32` · `tests/reconcile.test.ts:114`).
> 3. Two-stage rescue cascade (cheap fuzzy match, then LLM only on the ambiguous remainder): 82 flagged from 449 rejects, 3 false positives on founder review, and all 3 came from the fuzzy-only bucket; the LLM-confirmed bucket was 100% clean (`analytics@34f68d0` · `evals/rescue-summary.md:9`).
>
> **Opportunities (structured; one shown in full):**
>
> ### Build a deterministic dashboard generator
> - Status: proposed
> - First seen: 2026-07-18
> - Last observed: 2026-08-02
> - Friction: dashboard.html claims to be a generated view but regeneration is an LLM re-authoring pass that drifts every time.
> - Evidence: `app-one@f613245` · `dashboard.html` (prose-only sync churned 148/49 HTML lines versus 116 across all Markdown sources, including unprompted CSS refactoring); `app-one@9f4a118` · `README.md:18` ("never edit directly").
> - Pattern: hand-maintained generated artifact
> - Recommendation: script — input the three Markdown sources, render HTML through a fixed template, and produce zero unrelated churn on prose-only changes.
> - Effort: evening
> - Recurs: every content sync
>
> Other verdicts this run: permission allowlist audit → USE /fewer-permission-prompts (already installed); blank kill-gate detector → CREATE (grep script; a gate went stale within 24h of being written); stale-view detector → resolved without a build (zero observed drift; folded into the generator entry).
>
> **Consolidation:** 1 item marked done with implementation evidence; 2 entries merged; 8 structured items whose `Last observed` dates are 100+ days old flagged for a keep/kill call. Checkpoints advanced for both modes in both repos.
