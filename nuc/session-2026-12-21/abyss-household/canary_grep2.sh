#!/bin/bash
# canary_grep2.sh - second pass of canary.sh's root grep with GNU grep (BusyBox grep took 20+ min on the 8 GB swap
# with almost no reads). Patterns are piped from the first grep container's RAM tmpfs (/p/pat), never printed.
# Arg 1: that container's id. Prints counts only.
set -u
A="$1"
docker exec "$A" cat /p/pat | docker run -i --rm --network none --read-only --tmpfs /p -u 0 -v /:/host:ro \
  --entrypoint sh python:3.12-slim -c '
  cat > /p/pat; echo "patterns: $(wc -l < /p/pat)"
  echo "swap.img lines with a hit: $(LC_ALL=C grep -a -c -F -f /p/pat /host/swap.img)"
  echo "docker-dir files with a hit: $(LC_ALL=C grep -r -l -a -F -f /p/pat /host/var/lib/docker 2>/dev/null | wc -l)"
  echo "var-log files with a hit: $(LC_ALL=C grep -r -l -a -F -f /p/pat /host/var/log 2>/dev/null | wc -l)"
  echo "homelab log files with a hit: $(LC_ALL=C grep -r -l -a -F -f /p/pat /host/home/user/nuc-homelab/web/logs /host/home/user/nuc-homelab/logs 2>/dev/null | wc -l)"
'
