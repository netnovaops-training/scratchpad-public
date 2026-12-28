#!/bin/bash
# check_mem.sh - health, limit, current use and oom_kill count of the capped containers (P2-OPS-memory-limits).
# Run again after a week: any oom_kill above 0 means that limit is too low.
for n in jellyfin nuc-homelab-abyss-1 nuc-homelab-stirling-pdf-1 tika gotenberg paperless-ngx auth-nuc caddy-nuc voice-cpu; do
  id=$(docker inspect -f '{{.Id}}' "$n") || continue
  cg=/sys/fs/cgroup/system.slice/docker-$id.scope
  st=$(docker inspect -f '{{if .State.Health}}{{.State.Health.Status}}{{else}}{{.State.Status}}{{end}}' "$n")
  lim=$(( $(docker inspect -f '{{.HostConfig.Memory}}' "$n") >> 20 ))
  if [ -d "$cg" ]; then now=$(( $(cat $cg/memory.current) >> 20 )); oom=$(awk '/^oom_kill /{print $2}' $cg/memory.events); else now=-; oom=-; fi
  echo "$n $st limit=${lim}MB now=${now}MB oom_kill=$oom"
done
free -m | awk '/Mem|Swap/{print $1, "used", $3, "free", $4}'
for h in example.com drop.example.com abyss.example.com/new; do echo "$h $(curl -s -o /dev/null -w '%{http_code}' https://$h/)"; done
