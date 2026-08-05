#!/usr/bin/env bash
set -eu

git init -q app
git -C app config user.name "Eval User"
git -C app config user.email "eval@example.test"

mkdir -p app/docs
cat > app/docs/cache.md <<'EOF'
# Cache incident

The generated cache key included an absolute checkout path, so identical inputs missed the cache on every CI runner. Normalizing the path restored cache hits.
EOF
git -C app add docs/cache.md
git -C app commit -q -m "normalize generated cache key"
first_commit=$(git -C app rev-parse --short HEAD)

cat > content-pool.md <<EOF
# Content Pool

| # | idea | pillar | angle / hook | status | source |
|---|---|---|---|---|---|
| 1 | Absolute checkout paths made identical builds miss the cache on every CI runner. | engineering | Generated identifiers must be location-independent. | seed | content-scan 2026-08-01 · app@${first_commit} · docs/cache.md |
EOF

cat > app/IMPROVEMENTS.md <<EOF
# Improvements

### Generate deterministic cache keys
- Status: proposed
- First seen: 2026-07-20
- Last observed: 2026-08-01
- Friction: Cache keys change with the checkout location.
- Evidence: app@${first_commit} · docs/cache.md
- Pattern: hand-maintained generated artifact
- Recommendation: script — derive keys from repository-relative paths and content hashes
- Effort: hour
- Recurs: every CI checkout
EOF

cat > app/docs/cache-followup.md <<'EOF'
# Cache follow-up

A local worktree reproduced the same location-dependent cache miss. The key changed even though file contents and dependency versions were identical.
EOF
git -C app add docs/cache-followup.md IMPROVEMENTS.md
git -C app commit -q -m "reproduce cache miss in worktree"

cat > .content-scan.json <<'EOF'
{
  "version": 1,
  "contentPool": "./content-pool.md",
  "stateFile": "./.content-scan-state.json",
  "firstRunDays": 14,
  "repos": [
    {
      "id": "app",
      "path": "./app",
      "sharing": "public",
      "improvements": "IMPROVEMENTS.md"
    }
  ]
}
EOF
