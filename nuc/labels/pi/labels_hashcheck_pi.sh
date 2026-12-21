#!/bin/sh
# Compare `dc-stack` (labels included) config hashes with the live containers' config-hash label. Read-only.
# Hashes are written to a file from inside pass run (pass run masks stdout it thinks is secret).
# network_mode service:gluetun is resolved to container:<id> in a temp override, as compose does at create time.
cd /home/user/stack || exit 1
gid=$(docker inspect -f '{{.Id}}' gluetun)
o=/tmp/netmode-override.yml
printf 'services:\n' > $o
for s in ctrld qbittorrent firefox metube; do printf '  %s:\n    network_mode: "container:%s"\n' "$s" "$gid" >> $o; done
/home/user/bin/pass run --env-file secrets.refs -- sh -c "docker compose -p alex -f compose.yml -f compose-download.yml -f labels-core.yml -f labels-download.yml -f $o config --hash '*' > /tmp/h.txt"
same=0; diff=0
while read -r svc h; do
  live=$(docker ps -q --filter label=com.docker.compose.project=alex --filter label=com.docker.compose.service="$svc" | head -1 | xargs -r docker inspect -f '{{index .Config.Labels "com.docker.compose.config-hash"}}')
  [ -z "$live" ] && { echo "not running: $svc"; continue; }
  if [ "$live" = "$h" ]; then same=$((same+1)); else diff=$((diff+1)); echo "would change: $svc"; fi
done < /tmp/h.txt
echo "same $same, would change $diff"
rm -f /tmp/h.txt $o
