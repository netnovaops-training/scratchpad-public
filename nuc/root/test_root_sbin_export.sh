#!/bin/bash
# test_root_sbin_export.sh - run root-sbin-export.sh as root inside a throwaway container with fake
# /usr/local/sbin files, then check the safety rules. Nothing on the NUC itself is touched.
#   docker run --rm -v ~/root-sbin-export.sh:/s.sh:ro -v ~/test_root_sbin_export.sh:/t.sh:ro python:3.12-slim bash /t.sh
#
# WHAT IT CHECKS (16 PASS lines expected; any FAIL makes the exit code 1):
#   root crontab copied, 0440 and in SHA256SUMS; only the 3 good vault-* files kept (symlink, injection
#   name, >1 MB and non-vault names skipped); setuid stripped; content byte-exact; sums verify; folder
#   0750; second run leaves one snapshot and mirrors a removed file; a crashed run's leftover is cleaned;
#   "no crontab" + no vault files still succeeds; a symlinked output folder is refused.
#   OUTCOME 2026-11-21: 16/16 PASS on the NUC (python:3.12-slim).
#
# VARIABLES
#   fail       0 until any check fails, then 1; the exit code
#   S, O       the fake /usr/local/sbin and the output /var/backups/root-sbin inside the container
#   cur        the snapshot folder 'current' points at after the first run
#   first      that snapshot's name, to prove the second run replaced it
#   /tmp/nocron  marker file: while it exists the fake crontab acts like "no crontab for root"
#   /tmp/keep    where the vault-* files wait during the no-files case
set -u
# T0963 (2026-11-21): this script writes /usr/local/sbin, /usr/local/bin/crontab and /var/backups as root, which
# is only safe inside the throwaway container. Refuse anywhere else (Docker creates /.dockerenv in every container).
[ -f /.dockerenv ] || { echo "REFUSED: run this only inside the throwaway container (see the docker run line above)"; exit 2; }
fail=0
ok()  { echo "PASS $1"; }
bad() { echo "FAIL $1"; fail=1; }
groupadd -g 1000 server
S=/usr/local/sbin; O=/var/backups/root-sbin
mkdir -p "$S" /run /var/backups
printf '#!/bin/sh\necho backup\n' > "$S/vault-backup"; chmod 4755 "$S/vault-backup"   # setuid on purpose
printf 'unlock\n' > "$S/vault-unlock"; chmod 0700 "$S/vault-unlock"
printf 'old\n' > "$S/vault-backup.stale-aug29"
ln -s /etc/shadow "$S/vault-evil-link"                         # symlink: must be skipped
touch "$S/vault-\$(touch PWNED);touch PWNED"                    # shell-injection name: must be skipped
cd /tmp
head -c 2000000 /dev/zero > "$S/vault-huge"                     # over 1 MB: must be skipped
printf 'other\n' > "$S/not-vault"                               # not a vault-* name: ignored
# Fake crontab (the slim image has none): prints a root crontab, or exits 1 like "no crontab for root"
# when /tmp/nocron exists.
printf '#!/bin/sh\n[ -e /tmp/nocron ] && { echo "no crontab for root" >&2; exit 1; }\necho "1 0 * * * /usr/local/sbin/vault-backup"\n' > /usr/local/bin/crontab
chmod 755 /usr/local/bin/crontab

bash /s.sh >/tmp/out 2>&1 || bad "exit code"
cur="$O/$(readlink "$O/current")"
[ "$(cat "$cur/crontab-root.txt")" = "1 0 * * * /usr/local/sbin/vault-backup" ] && ok "root crontab copied" || bad "crontab-root.txt: $(cat "$cur/crontab-root.txt" 2>&1)"
[ "$(stat -c '%a %U %G' "$cur/crontab-root.txt")" = "440 root server" ] && ok "crontab copy 0440 root:server" || bad "crontab mode"
grep -q ' crontab-root.txt$' "$cur/SHA256SUMS" && ok "crontab in SHA256SUMS" || bad "crontab not in sums"
[ "$(ls "$cur" | sort | tr '\n' ' ')" = "SHA256SUMS crontab-root.txt vault-backup vault-backup.stale-aug29 vault-unlock " ] && ok "only the 3 good files + crontab" || { bad "file set: $(ls "$cur")"; cat /tmp/out; }
[ -e "$S/vault-\$(touch PWNED);touch PWNED" ] && [ ! -e /tmp/PWNED ] && [ ! -e "$cur/PWNED" ] && ok "injection name did not run" || bad "injection ran"
[ "$(stat -c '%a %U %G' "$cur/vault-backup")" = "440 root server" ] && ok "0440 root:server, setuid stripped" || bad "mode $(stat -c '%a %U %G' "$cur/vault-backup")"
cmp -s "$S/vault-unlock" "$cur/vault-unlock" && ok "content byte-exact" || bad "content changed"
(cd "$cur" && sha256sum --quiet --strict -c SHA256SUMS) && ok "SHA256SUMS verifies" || bad "sums"
[ "$(stat -c '%a %U %G' "$O")" = "750 root server" ] && ok "folder 0750 root:server" || bad "folder mode"

first=$(readlink "$O/current"); rm "$S/vault-backup.stale-aug29"
bash /s.sh >/dev/null 2>&1
[ "$(ls -A "$O" | grep -c '^\.snap\.')" = 1 ] && ok "second run: one snapshot left (no pile-up)" || bad "snapshots: $(ls -A "$O")"
[ "$(readlink "$O/current")" != "$first" ] && [ ! -e "$O/$first" ] && ok "old snapshot removed after flip" || bad "old snapshot"
[ ! -e "$O/current/vault-backup.stale-aug29" ] && ok "removed source is gone from copy (mirror)" || bad "stale file kept"

mkdir "$O/.snap.crash1"; bash /s.sh >/dev/null 2>&1
[ ! -e "$O/.snap.crash1" ] && ok "crashed-run leftover cleaned" || bad "leftover kept"

touch /tmp/nocron; mkdir -p /tmp/keep; mv "$S"/vault-* /tmp/keep/
bash /s.sh >/dev/null 2>&1 && ok "no crontab + no vault files: run still succeeds" || bad "no-crontab run failed"
[ "$(cat "$O/current/crontab-root.txt")" = "# no crontab for root" ] && (cd "$O/current" && sha256sum --quiet --strict -c SHA256SUMS) \
  && ok "no crontab: comment line, sums verify" || bad "no-crontab copy: $(ls -A "$O/current")"
rm /tmp/nocron; mv /tmp/keep/* "$S"/

rm -rf "$O"; ln -s /etc "$O"
bash /s.sh >/dev/null 2>&1 && bad "ran with symlinked target" || ok "refuses symlinked target folder"
exit $fail
