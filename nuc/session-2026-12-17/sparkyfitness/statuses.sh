#!/bin/sh
# Status of each gated host through Caddy (no cookies): used before/after a Caddy change and diffed.
for h in fitness tor drop example.com media music torrent abyss n8n grab homebox; do
  case $h in *.*) host=$h ;; *) host=$h.example.com ;; esac
  printf '%s %s\n' "$host" "$(curl -s -o /dev/null -w '%{http_code}' -H "Host: $host" http://127.0.0.1:8545/)"
done
