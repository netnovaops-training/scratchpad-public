#!/usr/bin/env bash
# remotes.sh FILE: for each repo path (first field of repo-inventory lines) print path | all remotes (host/path, creds stripped)
while IFS='|' read -r p rest; do
  p="${p% }"; [ -d "$p" ] || continue
  printf '%s |' "$p"; git -C "$p" remote -v 2>/dev/null | awk '$3=="(push)"{print $1"="$2}' | sed -E 's#://[^@/]*@#://#' | tr '\n' ' '; echo
done
