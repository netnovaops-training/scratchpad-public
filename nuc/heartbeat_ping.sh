#!/bin/sh
# heartbeat_ping.sh - "the house is alive" ping to a hosted dead-man switch (T0108 step 3, prepared 2026-11-24).
#
# The alarm must live OUTSIDE the house: everything inside dies with the power. healthchecks.io free tier
# (20 checks; Cronitor free = 5, checked 2026-11-24 via healthchecks.io's own comparison page) expects this
# ping every 5 minutes and emails + pushes (ntfy) when it stops (Jason's Answer c, 2026-11-21).
#
# The ping URL is a secret-ish value (anyone with it can fake "alive"), so it lives only in Proton Pass:
# vault "NUC services", item "Heartbeat ping URL", field "URL" (Jason creates it at step 2). It is read at
# run time through the ~/bin/pass wrapper, held in a variable, and NEVER printed or logged (pass-cli-safety).
# Until that item exists this script logs "no ping item yet" and exits 0, so it is safe to schedule early.
# Cron (when allowed): */5 * * * * /home/user/learning-src/heartbeat_ping.sh >> /home/user/heartbeat.log 2>&1
# Outcome: dry run 2026-11-24 autopilot (item missing -> clean exit); real ping waits on step 1-2.
set -u
VAULT="NUC services"
ITEM="Heartbeat ping URL"
URL=$("$HOME/bin/pass" item view --vault-name "$VAULT" --item-title "$ITEM" --field URL 2>/dev/null) || URL=""
URL=$(printf %s "$URL" | tr -d '\r\n ')
case "$URL" in
    https://*) ;;
    *) echo "$(date '+%F %T') heartbeat: no ping item yet (or not an https URL), skipped"; exit 0 ;;
esac
if curl -fsS -m 10 --retry 2 -o /dev/null "$URL" 2>/dev/null; then
    : # success is silent: a line every 5 minutes would only fill the log
else
    echo "$(date '+%F %T') heartbeat: ping failed (curl exit $?)"
fi
