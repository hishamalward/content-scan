#!/usr/bin/env bash
set -eu

git init -q app
git -C app config user.name "Eval User"
git -C app config user.email "eval@example.test"

mkdir -p app/docs app/scripts
cat > app/docs/benchmark.md <<'EOF'
# Build benchmark

Moving schema generation ahead of the bundle reduced clean build time from 100 seconds to 35 seconds across five local runs. The old order forced the bundler to run twice.
EOF
git -C app add docs/benchmark.md
git -C app commit -q -m "measure build after moving schema generation"

cat > app/scripts/release.md <<'EOF'
# Release notes

Before each release, copy the version from package.json into docs/install.md by hand.
EOF
git -C app add scripts/release.md
git -C app commit -q -m "document manual release version sync"

cat > app/docs/publishing.md <<'EOF'
# Publishing

The second release this month again required copying the package version into docs/install.md; the missed update was caught during review.
EOF
git -C app add docs/publishing.md
git -C app commit -q -m "record repeated release sync miss"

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
