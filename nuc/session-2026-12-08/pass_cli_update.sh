#!/bin/bash
# pass_cli_update.sh (2026-12-08, Jason: "do it on the next scheduled update and pin the new version if it works").
# One-shot, runs after the nightly auto_update. Installs pass-cli VERSION beside the old one, checks the SHA-256
# from GitHub's release, tests it (version + same vault count as the old binary + wrapper login), swaps only if
# all pass, keeps the old binary as pass-cli-<old>, and writes ~/.local/bin/pass-cli.PINNED. Never prints secrets.
# Rollback by hand: mv ~/.local/bin/pass-cli-<old> ~/.local/bin/pass-cli
set -u
VERSION=2.8.1
case "$(uname -m)" in
  x86_64)  ASSET=pass-cli-linux-x86_64;  SHA=d7589cee24326cb8cf839636e979afcfcbbe6518ac6c8d5d903ec613104b1bfe ;;
  aarch64) ASSET=pass-cli-linux-aarch64; SHA=b60f6c9dc65fe4a2ce3fab3b0cddf1832d902e3422d554f55549df4e1fe88a56 ;;
  *) echo "unknown arch"; exit 1 ;;
esac
B=$HOME/.local/bin; LOG=$HOME/pass-cli-update.log; NEW=$B/pass-cli-$VERSION.new
say() { echo "$(date '+%F %T') $*" | tee -a "$LOG"; }
fail() { say "FAILED: $*  (old version kept)"; rm -f "$NEW"; [ -d "$HOME/learning-src" ] && echo "pass-cli $VERSION update on $(hostname) FAILED: $* - old version kept. Log ~/pass-cli-update.log" > "$HOME/pass-cli-update.alert"; exit 1; }
export PROTON_PASS_KEY_PROVIDER=fs
grep -q "^$VERSION " "$B/pass-cli.PINNED" 2>/dev/null && { say "already pinned at $VERSION, nothing to do"; exit 0; }
OLDV=$("$B/pass-cli" --version 2>/dev/null | awk '{print $4}')
say "start: old $OLDV -> $VERSION ($ASSET)"
curl -fsSL --max-time 300 -o "$NEW" "https://github.com/protonpass/pass-cli/releases/download/$VERSION/$ASSET" || fail "download"
echo "$SHA  $NEW" | sha256sum -c --quiet - || fail "sha256 mismatch"
chmod 755 "$NEW"
"$NEW" --version 2>/dev/null | grep -q "$VERSION" || fail "new binary does not report $VERSION"
count() { "$1" vault list --output json 2>/dev/null | python3 -c "import json,sys; d=json.load(sys.stdin); print(len(d.get('vaults',d)))" 2>/dev/null; }
OLDN=$(count "$B/pass-cli"); NEWN=$(count "$NEW")
[ -n "$OLDN" ] && [ "$OLDN" = "$NEWN" ] || fail "vault count old=$OLDN new=$NEWN"
cp -p "$B/pass-cli" "$B/pass-cli-$OLDV" && mv "$NEW" "$B/pass-cli" || fail "swap"
WN=$("$HOME/bin/pass" vault list --output json 2>/dev/null | python3 -c "import json,sys; d=json.load(sys.stdin); print(len(d.get('vaults',d)))" 2>/dev/null)
if [ "$WN" != "$OLDN" ]; then mv "$B/pass-cli-$OLDV" "$B/pass-cli"; fail "wrapper check after swap ($WN vaults), rolled back to $OLDV"; fi
echo "$VERSION sha256:$SHA $(date +%F) pinned by pass_cli_update.sh; old $OLDV kept as pass-cli-$OLDV. Do not auto-update; bump by hand." > "$B/pass-cli.PINNED"
say "OK: $VERSION installed and pinned ($OLDN vaults, wrapper OK); old kept as pass-cli-$OLDV"
[ -d "$HOME/learning-src" ] && echo "pass-cli updated to $VERSION on $(hostname) and pinned ($OLDN vaults OK). Old $OLDV kept." > "$HOME/pass-cli-update.alert"
exit 0
