#!/bin/sh
# probe.sh OUT: status code of every Caddy path on example.com, no cookies (before/after diff for updates)
while read p; do printf '%s %s\n' "$p" "$(curl -s -o /dev/null -m 15 -w '%{http_code}' "https://example.com$p/")"; done < paths.txt > "$1"
