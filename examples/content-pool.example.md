# Content Pool

Sanitized example of a pool after a few months of use. Rows 2, 4, and 7 were typed by hand; the rest were appended by scans. Both kinds live in the same table on purpose — the habit is the asset, and the scan is there to catch what the habit misses.

Append a row whenever something is worth developing into public content. Only `idea` is required for manual entries.

Statuses: `seed` → `drafted` → `posted`; use `retired` when deciding against an idea while retaining its history.

| # | idea | pillar | angle / hook | status | source |
|---|---|---|---|---|---|
| 1 | Push-to-deploy died silently after a username rename: the platform linkage still pointed at the old org while the remote moved, so pushes succeeded and no deploy ran for three days. | process | Silent success is worse than a loud failure; the integration had no reason to tell anyone. | seed | content-scan 2026-08-02 · app-one@081e8cf · docs/deploy.md:18 |
| 2 | Reviewers approve the diff they were shown, not the diff that ships. Rebases between review and merge are unreviewed code. | process | The gap nobody owns. | drafted | |
| 3 | A reconciliation anchor that advanced only on non-empty rounds under-counted forever: a zero-booking round carried its deficit forward and never reconciled. | engineering | Store `{value, at}`, not a bare value, whenever an anchor can legitimately observe nothing. | posted | content-scan 2026-08-02 · analytics@b6a290f · src/reconcile.ts:81 |
| 4 | Every "we'll clean it up next sprint" I have written became permanent within two sprints. | process | Cheap honesty about what a TODO actually is. | seed | |
| 5 | In a two-stage rescue cascade, all 3 false positives came from the cheap fuzzy stage; the LLM-confirmed bucket was 100% clean across 82 flagged records. | ai-systems | The expensive stage was not the risk. Spend the review budget on the cheap stage's output. | seed | content-scan 2026-08-02 · analytics@34f68d0 · evals/rescue-summary.md:9 |
| 6 | A batch job lost 100% of its LLM spend to an idle database socket the pool dropped mid-run; the work was done and unwritable. | engineering | Cost is incurred before the result is durable. Checkpoint on spend, not on completion. | seed | content-scan 2026-03-04 · analytics@24a3c11 · docs/postmortem.md:22 |
| 7 | Retired: "prompt engineering is dead" — I could not support it and stopped believing it. | | | retired | |
