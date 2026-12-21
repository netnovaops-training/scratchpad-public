#!/bin/sh
# audit_commit.sh - commit ONLY the machine-written audit folders of ~/nuc-homelab (T0870 loose end, 2026-11-24).
#
# Why: github_pull.py (06:00 + 20:00) rewrites audit/github/*.json and break_finder_daily.py (05:10) writes
# audit/break-finder/, but nothing committed them, so nuc-homelab was dirty again every morning (found
# 2026-11-20 22:30 autopilot, T0063 close). Cron runs this at 06:20 and 20:20, after both writers.
#
# Path-limited on purpose: `git commit -- <paths>` commits only these two folders even when other files are
# staged or modified (on 2026-11-24 abyss/ and TODO-ALL.md had unrelated uncommitted edits; they must stay
# untouched for their own session). Never `git add -A`. No change -> no commit, exit 0.
# Outcome: first run by hand 2026-11-24 autopilot, see the T0870 Review line of that day.
set -eu
REPO="$HOME/nuc-homelab"
PATHS="audit/github audit/break-finder"
cd "$REPO"
# shellcheck disable=SC2086  # PATHS is a fixed list of two folder names, word splitting is intended
git add -- $PATHS
# shellcheck disable=SC2086
if git diff --cached --quiet -- $PATHS; then
    echo "$(date '+%F %T') audit_commit: nothing to commit"
    exit 0
fi
# shellcheck disable=SC2086
git commit -q -m "audit: github pull + break-finder results $(date '+%F %H:%M')" -- $PATHS
echo "$(date '+%F %T') audit_commit: $(git log --oneline -1)"
