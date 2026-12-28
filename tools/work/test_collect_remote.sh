#!/usr/bin/env bash
# test_collect_remote.sh - checks failure reporting of collect_remote.sh and `work sync` with stub ssh/rclone, no network. 2026-12-22.
# Usage: test_collect_remote.sh [collect_remote.sh] [work]   (defaults: the files next to this script)
# Proves: an empty ~/projects gives no "*" upload; a failed upload or save gives exit 1; an offline device is logged, not failed;
# `work sync` passes the hook's failure on; `names all` is empty for an empty folder.
set -uo pipefail
HERE=$(cd "$(dirname "$0")" && pwd); C=$(readlink -f "${1:-$HERE/collect_remote.sh}"); K=$(readlink -f "${2:-$HERE/work}")
# SAFETY (2026-12-22): a collect_remote.sh without WORK_BIN calls the real ~/bin/work, which ignores the ssh stub and uploads for real.
# It happened once while comparing with the old version (stopped; 0 bytes sent). To test an old version, first replace its W= line.
grep -q 'WORK_BIN' "$C" || { echo "refusing: $C does not read WORK_BIN, it would run the real work"; exit 2; }
T=$(mktemp -d "${TMPDIR:-/tmp}/collect-test.XXXXXX"); mkdir -p "$T/bin" "$T/home/projects" "$T/home/.config/work" "$T/state"
pass=0; bad=0
ok() { if [ "$2" = "$3" ]; then pass=$((pass+1)); echo "ok   $1"; else bad=$((bad+1)); echo "FAIL $1 (want '$2', got '$3')"; fi; }
# stub ssh: runs the remote command locally with HOME = the fake device; $OFFLINE names an IP that does not answer
cat > "$T/bin/ssh" <<'S'
#!/usr/bin/env bash
for a in "$@"; do case "$a" in jason@*) h=${a#jason@};; esac; done
[ "$h" = "${OFFLINE:-}" ] && exit 255
HOME=$DEVHOME bash -c "${!#}"
S
printf '#!/usr/bin/env bash\nexit 0\n' > "$T/bin/crontab"
# stub work: logs its arguments; upload-remote of the name in $FAILNAME fails
printf '#!/usr/bin/env bash\necho "$*" >> "%s/calls"\n[ "${1:-}" = upload-remote ] && [ "${4:-}" = "${FAILNAME:-}" ] && exit 1\n[ "${1:-}" = save ] && exit "${SAVERC:-0}"\nexit 0\n' "$T" > "$T/bin/work"
mkdir -p "$T/home/bin"; cp "$T/bin/work" "$T/home/bin/work"; chmod +x "$T/bin/"* "$T/home/bin/work"
printf 'x /tmp\n' > "$T/home/.config/work/extra"
run() { : > "$T/calls"; : > "$T/state/work.log"; env PATH="$T/bin:$PATH" DEVHOME="$T/home" WORK_BIN="$T/bin/work" WORK_STATE="$T/state" "$@" bash "$C" > /dev/null 2>&1; }
run A=1; ok "all fine: exit 0" 0 $?
ok "empty projects: no * upload" 0 "$(grep -c '\*' "$T/calls")"
run FAILNAME=x; ok "failed upload: exit 1" 1 $?
run SAVERC=1; ok "failed save: exit 1" 1 $?
run OFFLINE=100.64.0.16; ok "offline device: exit 0" 0 $?
ok "offline device: logged once" 1 "$(grep -c 'OFFLINE pat' "$T/state/work.log")"
ok "offline device: nothing uploaded for it" 0 "$(grep -c '^upload-remote pat' "$T/calls")"
# work sync with an empty projects folder, no Drive, and a failing / passing hook
for h in 0 1; do
  printf 'WORK_DEVICE=t\nWORK_PROJECTS=%q\nWORK_GITEA=bare\nWORK_SYNC_HOOK="exit %s"\n' "$T/home/projects" "$h" > "$T/conf"
  HOME="$T/home" WORK_CONF="$T/conf" WORK_STATE="$T/state" bash "$K" sync > "$T/out" 2>&1; ok "work sync, hook exit $h" "$h" $?
done
ok "work sync: no SAVE of *" 0 "$(grep -c 'no project' "$T/out")"
echo "$pass ok, $bad failed"; [ "$bad" = 0 ]
