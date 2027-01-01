#!/usr/bin/env bash
# Daily scrape from a machine whose IP Ritaj accepts, then commit and push data/.
# Needs Byparr (FlareSolverr-compatible solver) running on localhost:8191; see README.md.
set -euo pipefail

cd "$(dirname "$0")/.."

uv run python -m bzu_catalog scrape --newest 3 --out data

git add data
if git diff --cached --quiet; then
  echo "No changes."
  exit 0
fi
git config user.name "github-actions[bot]"
git config user.email "41898282+github-actions[bot]@users.noreply.github.com"
# Only index.json changed means a plain daily check; anything else is new schedule data
if [ -n "$(git diff --cached --name-only -- . ':(exclude)data/index.json')" ]; then msg="Update catalog"; else msg="Daily check"; fi
git commit -m "$msg: $(date -u +'%Y-%m-%d %H:%M UTC')"
git push
