#!/usr/bin/env bash
# repo_inventory.sh ROOT... : one line per git copy under ROOT: path | remote | branch | dirty files | commits not on remote
# Read-only (git status / rev-list only). Written 2026-12-21 for P1-OPS-one-universal-project-folder-per-device.
for root in "$@"; do
  find "$root" -maxdepth 5 \( -name node_modules -o -name .cache -o -name target -o -name '#recycle' -o -name abyss-mounts \) -prune -o \( -name .git -print \) 2>/dev/null
done | while read -r g; do
  d=$(dirname "$g")
  r=$(git -C "$d" remote get-url origin 2>/dev/null | sed -E 's#https?://[^@/]*@#https://#; s#^.*/([^/]+/[^/]+)$#\1#')
  b=$(git -C "$d" rev-parse --abbrev-ref HEAD 2>/dev/null)
  dirty=$(git -C "$d" status --porcelain 2>/dev/null | wc -l)
  ahead=$(git -C "$d" rev-list --count @{u}..HEAD 2>/dev/null || echo "no-upstream")
  printf '%s | %s | %s | dirty=%s | unpushed=%s\n' "$d" "${r:-none}" "$b" "$dirty" "$ahead"
done
