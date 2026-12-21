#!/usr/bin/env bash
# 2026-12-21: before deleting C:\Users\USER\tmp\wipb\*.git (local bares used to ship refs/wip), prove each
# bare's refs/wip/* are on its server with the same sha. jasons-site -> NUC bare repo (never Gitea), others ->
# Gitea via the tunnel on 13000. Prints READY or KEEP per bare. Run under pass-cli run (GITEA_TOKEN).
set -u
cd /c/Users/USER/tmp/wipb || exit 1
ssh -f -N -o ExitOnForwardFailure=yes -L 13000:127.0.0.1:3000 nuc </dev/null >/dev/null 2>&1 || true
auth=$(printf 'Jason:%s' "$GITEA_TOKEN" | base64 -w0)
for b in *.git; do
  n=${b%.git}
  if [ "$n" = jasons-site ]; then url=ssh://server@100.64.0.10:850/home/user/repos/jasons-site.git; hdr=()
  else url=http://127.0.0.1:13000/Jason/$b; hdr=(-c "http.extraHeader=Authorization: Basic $auth"); fi
  loc=$(git -C "$b" for-each-ref --format='%(objectname) %(refname)' refs/wip | sort)
  [ -n "$loc" ] || { echo "KEEP $n (no refs/wip, look by hand)"; continue; }
  rem=$(git "${hdr[@]}" ls-remote "$url" 'refs/wip/*' 2>/dev/null | awk '{print $1" "$2}' | sort)
  miss=$(comm -23 <(echo "$loc") <(echo "$rem") | wc -l)
  if [ "$miss" -eq 0 ]; then echo "READY $n ($(echo "$loc" | wc -l) refs on server)"; else echo "KEEP $n ($miss refs missing)"; fi
done
