#!/usr/bin/env bash
# test_t0953.sh - T0953 proof with a FAKE gh on PATH (no GitHub call, no token used) and a throw-away HOME.
#   bash test_t0953.sh PATCHED_github_pull.py
# Scenarios: ok (two repos with findings) -> files written, last-ok, exit 0; featureoff (404 / "not enabled")
# -> still [] = no findings, exit 0; ratelimit on one repo -> its old file kept, the other updated, alert, exit 1;
# listfail -> no files touched, alert, exit 1.
# Variables: PY (the script under test), T (throw-away HOME), BIN (fake gh), fails.
set -u
PY=$1; T=$(mktemp -d); BIN=$T/bin; mkdir -p "$BIN" "$T/nuc-homelab/audit/github"; fails=0
cat > "$BIN/gh" <<'EOF'
#!/usr/bin/env bash
# fake gh: GH_SCENARIO picks the answers
case "$*" in
  "repo list"*) [ "$GH_SCENARIO" = listfail ] && { echo "error connecting to api.github.com" >&2; exit 1; }; printf 'alpha\nbeta\n'; exit 0 ;;
esac
path=""; for a in "$@"; do case "$a" in repos/*) path=$a ;; esac; done
if [ "$GH_SCENARIO" = ratelimit ] && [[ "$path" == repos/netnovaops-training/beta* ]]; then
  echo "gh: API rate limit exceeded for user (HTTP 403)" >&2; exit 1; fi
if [ "$GH_SCENARIO" = featureoff ] && [[ "$path" == *code-scanning* ]]; then
  echo "gh: no analysis found (HTTP 404)" >&2; exit 1; fi
if [ "$GH_SCENARIO" = featureoff ] && [[ "$path" == *dependabot* ]]; then
  echo "gh: Dependabot alerts are disabled for this repository. (HTTP 403)" >&2; exit 1; fi
case "$path" in
  *code-scanning/alerts*) echo '[{"rule":{"id":"py/x","severity":"error"},"tool":{"name":"CodeQL"},"most_recent_instance":{"location":{"path":"a.py","start_line":3},"message":{"text":"m"}},"html_url":"u"}]' ;;
  *dependabot/alerts*) echo '[]' ;;
  *check-runs*|*pulls/comments*|*actions/artifacts*) echo '[]' ;;
  *) echo 'main' ;;
esac
EOF
chmod +x "$BIN/gh"
run() { HOME=$T PATH="$BIN:$PATH" GH_SCENARIO=$1 python3 "$PY" > "$T/out.txt" 2>&1; echo $?; }
check() { if eval "$2"; then echo "PASS $1"; else echo "FAIL $1"; fails=1; fi; }
G=$T/nuc-homelab/audit/github

rc=$(run ok)
check "ok: exit 0, both files with 1 code-scanning finding, last-ok written, no alert" \
  '[ "$rc" = 0 ] && grep -q "py/x" $G/alpha.json && grep -q "py/x" $G/beta.json && [ -f $T/github-pull.last-ok ] && [ ! -f $T/github-pull.alert ]'
cp $G/beta.json $T/beta.before
rc=$(run featureoff)
check "feature off (404 / disabled) still means no findings: exit 0, empty lists" \
  '[ "$rc" = 0 ] && python3 -c "import json,sys; d=json.load(open(\"$G/alpha.json\")); sys.exit(0 if d[\"code_scanning\"]==[] and d[\"dependabot\"]==[] else 1)"'
run ok >/dev/null; cp $G/beta.json $T/beta.before; rm -f $T/github-pull.last-ok
rc=$(run ratelimit)
check "rate limit on beta: exit 1, beta.json unchanged, alpha updated, alert names beta, no last-ok" \
  '[ "$rc" = 1 ] && cmp -s $G/beta.json $T/beta.before && grep -q "py/x" $G/alpha.json && grep -q "beta" $T/github-pull.alert && [ ! -f $T/github-pull.last-ok ]'
check "... the log says FAIL beta and previous kept" 'grep -q "FAIL beta" $T/out.txt && grep -q "kept" $T/out.txt'
rm -f $T/github-pull.alert; cp $G/alpha.json $T/alpha.before
rc=$(run listfail)
check "repo list fails: exit 1, alert, files untouched, no traceback" \
  '[ "$rc" = 1 ] && [ -f $T/github-pull.alert ] && cmp -s $G/alpha.json $T/alpha.before && ! grep -q Traceback $T/out.txt'
trash-put "$T"
[ $fails = 0 ] && echo "ALL PASS" || echo "SOME FAILED"
exit $fails
