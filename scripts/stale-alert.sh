#!/usr/bin/env bash
# Opens an issue when the schedules haven't been checked for a few days, and closes it once they have.
# Only reads data/index.json. Needs gh, and GH_REPO naming the repository. NOW (seconds) is for the tests.
set -euo pipefail
DAYS=${DAYS:-4} # birzeit.me warns its visitors at 7, so this leaves a few days to act
TITLE="The schedules are out of date"

checked=$(jq -r '.checked_at // empty' "${INDEX:-data/index.json}")
[ -n "$checked" ] || { echo "::error::data/index.json has no checked_at"; exit 1; }
age=$(jq -n --arg t "$checked" --argjson now "${NOW:-$(date +%s)}" '(($now - ($t | sub("\\+00:00$"; "Z") | fromdateiso8601)) / 86400) | floor')
open=$(gh issue list --state open --search "in:title \"$TITLE\"" --json number,title --jq "[.[] | select(.title == \"$TITLE\")][0].number // empty")

if [ "$age" -ge "$DAYS" ]; then
  echo "Last checked $age days ago ($checked)"
  if [ -n "$open" ]; then echo "Issue #$open is already open"; exit 0; fi
  gh issue create --title "$TITLE" --body "Ritaj was last checked on ${checked%%T*}, $age days ago. birzeit.me tells its visitors once the data is 7 days old.

Update the schedules as the README describes. This issue closes by itself the day after."
else
  echo "Up to date: last checked $age day(s) ago ($checked)"
  if [ -n "$open" ]; then gh issue close "$open" --comment "Checked again on ${checked%%T*}."; fi
fi
