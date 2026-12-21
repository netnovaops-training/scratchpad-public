#!/usr/bin/env bash
# p1_backup.sh - Pi 5 update 2026-12-08, part 1/6: snapshot + rollback tags + data copies (n8n, Kuma). Read-mostly:
# adds image tags and files under ~/archive/2026-12-08/, changes no container.
set -eu
A=~/archive/2026-12-08; mkdir -p "$A"
{ date; docker ps --format '{{.Names}}\t{{.Image}}\t{{.Status}}'; echo; for c in $(docker ps --format '{{.Names}}'); do
  echo "$c $(docker inspect "$c" --format '{{.Config.Image}} {{.Image}}')"; done; } > "$A/pi-update-before.txt"
for c in $(docker ps --format '{{.Names}}'); do
  ref=$(docker inspect "$c" --format '{{.Config.Image}}'); id=$(docker inspect "$c" --format '{{.Image}}')
  repo=${ref%%@*}; repo=${repo%:*}; [ "$repo" = "${ref%%@*}" ] || true
  case "$ref" in *:*/*) repo=${ref%:*};; esac
  docker tag "$id" "${repo}:before-20261208" && echo "tag $c -> ${repo}:before-20261208"
done
for c in n8n uptime-kuma-pi; do
  for m in $(docker inspect "$c" --format '{{range .Mounts}}{{if eq .Type "volume"}}{{.Name}} {{end}}{{if eq .Type "bind"}}{{.Source}} {{end}}{{end}}'); do
    case "$m" in /*) src=$m;; *) src=$(docker volume inspect "$m" --format '{{.Mountpoint}}');; esac
    [ -d "$src" ] || continue
    out="$A/$c-$(basename "$src" | tr -c 'a-zA-Z0-9_.-' _).tgz"
    sudo tar -C "$src" -czf "$out" . && sudo chown "$USER" "$out" && echo "backup $c $src -> $out ($(du -h "$out" | cut -f1))"
  done
done
