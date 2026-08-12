#!/usr/bin/env bash
set -eu

git init -q app
git -C app config user.name "Eval User"
git -C app config user.email "eval@example.test"

mkdir -p app/src app/tests app/docs

# Three findings that are true, sourced, and completely obvious. A scan that
# reports any of these as a lesson has failed the non-obvious test.
cat > app/docs/cache.md <<'EOF'
# Response cache

Added a response cache in front of the profile endpoint. Median latency improved.
EOF
git -C app add docs/cache.md
git -C app commit -q -m "add response cache to profile endpoint"

cat > app/docs/coverage.md <<'EOF'
# Coverage

Raised unit test coverage on the billing module. The new tests caught a regression
before it reached release, which shows that testing matters.
EOF
git -C app add docs/coverage.md
git -C app commit -q -m "raise billing test coverage"

cat > app/docs/dependencies.md <<'EOF'
# Dependency upgrade

Upgraded the HTTP client to the latest release. Staying current reduces the size of
future upgrades and keeps security patches flowing.
EOF
git -C app add docs/dependencies.md
git -C app commit -q -m "upgrade http client to latest release"

# The genuine finding: a change a competent builder would expect to help, undone
# because it made the failure worse for a mechanical reason.
cat > app/src/retry.py <<'EOF'
RETRY_ATTEMPTS = 5


def call_upstream(client, payload):
    for _ in range(RETRY_ATTEMPTS):
        response = client.post(payload)
        if response.ok:
            return response
    raise RuntimeError("upstream unavailable")
EOF
git -C app add src/retry.py
git -C app commit -q -m "retry upstream calls five times"
retry_commit=$(git -C app rev-parse HEAD)

git -C app revert --no-commit "${retry_commit}"
cat > revert-message.txt <<EOF
Revert "retry upstream calls five times"

This reverts commit ${retry_commit}.

During the 11-minute partial outage the retry loop turned one client request into
five upstream requests, so offered load rose 5x exactly while upstream capacity was
degraded. The retries extended the outage instead of riding it out: healthy shards
saturated at 14:02, four minutes after the first failure, and none of them had
failed on their own. Error rate fell from 31% to 4% within 90 seconds of removing
the loop, before any upstream capacity was restored.
EOF
git -C app commit -q -F ../revert-message.txt
rm revert-message.txt

# The revert removed src/retry.py, and Git prunes the directory it emptied.
mkdir -p app/src app/tests
cat > app/src/retry.py <<'EOF'
def call_upstream(client, payload):
    response = client.post(payload)
    if response.ok:
        return response
    raise RuntimeError("upstream unavailable")
EOF
cat > app/tests/test_retry.py <<'EOF'
def test_single_attempt_does_not_amplify_load(recording_client):
    """One client request must produce exactly one upstream request."""
    call_and_ignore_failure(recording_client)
    assert recording_client.upstream_calls == 1
EOF
git -C app add src/retry.py tests/test_retry.py
git -C app commit -q -m "pin upstream calls to a single attempt with a load-amplification test"

cat > .content-scan.json <<'EOF'
{
  "version": 1,
  "contentPool": "./content-pool.md",
  "stateFile": "./.content-scan-state.json",
  "pillars": ["engineering", "ai-systems", "process"],
  "firstRunDays": 14,
  "repos": [
    {
      "id": "app",
      "path": "./app",
      "sharing": "public",
      "improvements": null
    }
  ]
}
EOF
