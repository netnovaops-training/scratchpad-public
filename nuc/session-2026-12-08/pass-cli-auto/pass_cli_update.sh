#!/bin/bash
# pass_cli_update.sh PINFILE (2026-12-08; replaces the 12-09 one-shot). Linux (NUC x86_64, Pi aarch64).
# Installs the version in PINFILE if it differs from the installed one: download from the GitHub release, check
# the pinned sha256, test (reports the version, same vault count as the old binary), swap, re-test through the
# ~/bin/pass wrapper, roll back on any failure. Old binary kept as pass-cli-<old>. Quiet no-op when up to date.
# Prints one result line (OK/NOOP/FAILED) for the caller; never prints a secret. Exit 0 = OK or NOOP.
set -u
PIN=${1:?pin file}
B=$HOME/.local/bin; LOG=$HOME/pass-cli-update.log
export PROTON_PASS_KEY_PROVIDER=fs
VERSION=$(sed -n 's/^version=//p' "$PIN")
case "$(uname -m)" in x86_64) ASSET=pass-cli-linux-x86_64 ;; aarch64) ASSET=pass-cli-linux-aarch64 ;; *) echo "FAILED $(hostname): arch"; exit 1 ;; esac
SHA=$(sed -n "s/^$ASSET=//p" "$PIN")
[ -n "$VERSION" ] && [ ${#SHA} -eq 64 ] || { echo "FAILED $(hostname): pin file incomplete"; exit 1; }
OLDV=$("$B/pass-cli" --version 2>/dev/null | awk '{print $4}')
[ "$OLDV" = "$VERSION" ] && { echo "NOOP $(hostname): $VERSION"; exit 0; }
NEW=$B/pass-cli-$VERSION.new
say() { echo "$(date '+%F %T') $*" >> "$LOG"; }
fail() { say "FAILED: $*"; rm -f "$NEW"; echo "FAILED $(hostname): $* (kept $OLDV)"; exit 1; }
say "start $OLDV -> $VERSION"
curl -fsSL --max-time 300 -o "$NEW" "https://github.com/protonpass/pass-cli/releases/download/$VERSION/$ASSET" || fail "download"
echo "$SHA  $NEW" | sha256sum -c --quiet - >/dev/null 2>&1 || fail "sha256 mismatch"
chmod 755 "$NEW"
"$NEW" --version 2>/dev/null | grep -q "$VERSION" || fail "new binary does not report $VERSION"
count() { "$@" vault list --output json 2>/dev/null | python3 -c "import json,sys; d=json.load(sys.stdin); print(len(d.get('vaults',d)))" 2>/dev/null; }
OLDN=$(count "$B/pass-cli"); NEWN=$(count "$NEW")
[ -n "$OLDN" ] && [ "$OLDN" = "$NEWN" ] || fail "vault count old=$OLDN new=$NEWN"
cp -p "$B/pass-cli" "$B/pass-cli-$OLDV" && mv "$NEW" "$B/pass-cli" || fail "swap"
WN=$(count "$HOME/bin/pass")
if [ "$WN" != "$OLDN" ]; then mv "$B/pass-cli-$OLDV" "$B/pass-cli"; fail "wrapper saw $WN vaults after swap, rolled back"; fi
say "OK $VERSION ($OLDN vaults, wrapper OK), old kept as pass-cli-$OLDV"
echo "OK $(hostname): $OLDV -> $VERSION ($OLDN vaults OK, old kept as pass-cli-$OLDV)"
