#!/usr/bin/env bash
# Cron wrapper for guide_on_demand.py (every 15 min). 2026-12-21. Cheap exit with no Pass call while the guide is
# fresh: guide_on_demand.py stores the guide's last refresh time in the state file; younger than 20 h = nothing to do.
# Otherwise read the API key from Pass and let the script decide (refresh if someone used Jellyfin in 24 h).
S=$HOME/.local/state/livetv-guide.json
r=$(grep -o '"refreshed": "[^"]*"' "$S" 2>/dev/null | cut -d'"' -f4)
if [ -n "$r" ] && [ $(( $(date +%s) - $(date -d "$r" +%s 2>/dev/null || echo 0) )) -lt 72000 ]; then exit 0; fi
exec /home/user/bin/pass run --env-file /home/user/nuc-homelab/.env -- /usr/bin/python3 /home/user/nuc-homelab/livetv/guide_on_demand.py
