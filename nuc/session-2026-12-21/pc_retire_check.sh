#!/usr/bin/env bash
# pc_retire_check.sh LIST: for each "path|repo": list ignored files that are not rebuildable (would be lost on delete),
# flag secret-looking ones (block), then re-snapshot into the local bare C:/Users/USER/tmp/wipb/<repo>.git.
# Prints one verdict line per copy: READY / BLOCK (reason). Deletes nothing.
S=$(dirname "$0"); B=/c/Users/USER/tmp/wipb; mkdir -p $B
RB='node_modules|__pycache__|\.pyc$|(^|/)target/|\.venv|(^|/)venv/|\.cache|(^|/)dist/|(^|/)build/|\.pytest_cache|\.ruff_cache|\.mypy_cache|\.gradle/|(^|/)\.idea/|\.cxx/|(^|/)out/|\.next/|\.kotlin/|local\.properties$|\.DS_Store'
while IFS='|' read -r p r; do
  [ -d "$p" ] || { echo "GONE $p"; continue; }
  keep=$(git -C "$p" status --ignored --porcelain 2>/dev/null | sed -n 's/^!! //p' | grep -vE "$RB")
  sec=$(printf '%s\n' "$keep" | grep -iE '(^|/)\.env|\.env$|signing|keystore|\.jks$|secret|credential|\.pem$|\.key$|token' | head -3 | tr '\n' ' ')
  [ -d "$B/$r.git" ] || git init -q --bare "$B/$r.git"
  res=$(bash "$S/wip_push.sh" "$p" "$B/$r.git" pc < /dev/null 2>&1 | tail -1)
  case "$res" in OK*) ;; *) echo "BLOCK $p (snapshot: $res)"; continue;; esac
  if [ -n "$sec" ]; then echo "BLOCK $p (secret-looking ignored files: $sec)"; continue; fi
  n=$(printf '%s' "$keep" | grep -c .)
  echo "READY $p|$r|ignored-keep=$n"
done < "$1"
