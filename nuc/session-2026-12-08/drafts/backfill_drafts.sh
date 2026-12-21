#!/bin/bash
# backfill_drafts.sh - one-time backfill (2026-12-08): draft badges for closed tickets with none, then judge them,
# in batches under the same lock as the 10-min cron (which skips while a batch runs). Stops when a round does nothing
# (all done, or the PC is off: failures wait 6 h and the cron picks them up later). Log: ~/ticket-stats/brief.log.
cd ~/nuc-homelab/bin || exit 1
for round in $(seq 1 60); do
  d=$(flock /tmp/ticket_brief.lock python3 ticket_draft_badges.py --backfill --max 10 | grep -oP "drafted \K\d+")
  j=$(flock /tmp/ticket_brief.lock python3 ticket_judge.py --backfill --max 30 | grep -oP "judged \K\d+")
  echo "$(date +%H:%M) round $round drafted ${d:-0} judged ${j:-0}; $(python3 ticket_draft_badges.py --left)"
  [ "${d:-0}" = 0 ] && [ "${j:-0}" = 0 ] && break
done
echo "$(date +%H:%M) backfill loop ended"
