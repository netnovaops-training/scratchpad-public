#!/usr/bin/env bash
# pc_push_via_nuc.sh LIST: snapshot every "path|repo" copy into one local bare per Gitea repo
# (C:/Users/USER/tmp/wipb/<repo>.git, refs namespaced per copy), then ship each bare to Gitea through the NUC.
S=$(dirname "$0"); B=/c/Users/USER/tmp/wipb; mkdir -p $B
while IFS='|' read -r p r; do
  [ -n "$p" ] || continue
  [ -d "$B/$r.git" ] || git init -q --bare "$B/$r.git"
  bash "$S/wip_push.sh" "$p" "$B/$r.git" pc < /dev/null 2>&1 | sed "s#^#[$r] #"
done < "$1"
for b in $B/*.git; do bash "$S/ship_bare_to_gitea.sh" "$b" "$(basename "$b" .git)"; done
