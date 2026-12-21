#!/bin/bash
# root-sbin-export - root's nightly copy of the root-only /usr/local/sbin/vault-* scripts into a ROOT-OWNED
# folder the server user can read, so backup-meta.sh (01:20, server) can hand them to Kopia (01:30).
#
# Install once (Jason, as root; root-owned so the server user cannot change what root runs):
#   sudo install -m 0755 -o root -g root /home/user/root-sbin-export.sh /usr/local/sbin/root-sbin-export
# Root crontab (sudo crontab -e), replacing the 11-19 one-liner:
#   10 1 * * * /usr/local/sbin/root-sbin-export >> /var/log/root-sbin-export.log 2>&1
#
# Why not the 11-19 one-liner (root cp into /home/user/.backup-meta, then chown -R): root wrote into a
# folder the server user owns. server could swap that folder or a file in it for a symlink, and root's
# cp would then overwrite whatever the link points at (any file on the box). Here root writes ONLY into
# /var/backups/root-sbin, which root owns; server can read it (group) but not change it.
#
# Safety rules (Jason 2026-11-19: atomic, no duplicates, sanitized, no code injection):
#   - atomic: each run builds a fresh snapshot folder, then one rename(2) flips the 'current' link to it;
#     a reader sees the old set or the new set, never half. A crashed run leaves only a .snap.* folder,
#     removed by the next run.
#   - no duplicates: one fixed name per source file, the old snapshot is deleted after the flip, and a
#     file gone from /usr/local/sbin is gone from the copy too (mirror, not pile-up). Kopia keeps history.
#   - sanitized: only names matching vault-[A-Za-z0-9._-]; only regular files (no symlinks, devices,
#     folders); 1 MB cap; every copy is mode 0440 (no exec, no setuid/setgid), owner root, group server.
#     The CONTENT is copied byte-exact on purpose: a backup that edits the script is not a backup.
#   - no code runs from the copies: nothing executes or serves them. They are not in a web root, not in
#     the secret-free Scratchpad export (config_export.py skips usr-local-sbin), and SHA256SUMS lets the
#     reader prove each file is the one root copied.
#   - one run at a time (flock), and refuse to work if the target folder is a symlink or not root's.
#
# WHAT IT WRITES: /var/backups/root-sbin/current -> .snap.XXXXXX/ holding the vault-* copies,
# crontab-root.txt (root's crontab -l, since 11-21) and SHA256SUMS over all of them; one log line per run
# in /var/log/root-sbin-export.log. Tested by test_root_sbin_export.sh (throwaway container, 16 checks).
#
# VARIABLES
#   SRC     /usr/local/sbin, where the vault-* scripts live
#   OUT     /var/backups/root-sbin, root-owned output folder (0750 root:server)
#   GROUP   server: the group that may read the copies (the backup user)
#   MAX     1048576: size cap in bytes; a bigger vault-* file is skipped, not copied
#   NEW     this run's fresh .snap.XXXXXX folder (removed by the ERR trap if the run fails)
#   n       how many vault-* files were copied (printed in the log line)
#   f, name the source file in the loop and its bare name
#   names   files listed in SHA256SUMS: crontab-root.txt plus every copied vault-* name
#   p       loop variable while building names
#   old     the snapshot 'current' pointed at before the flip (for the log line)
#   fd 9    the flock lock on /run/root-sbin-export.lock
#
# EXIT: 0 on success or when another run holds the lock; 1 when OUT is a symlink or not root's.
set -euo pipefail
umask 027
SRC=/usr/local/sbin
OUT=/var/backups/root-sbin
GROUP=server
MAX=1048576

exec 9>/run/root-sbin-export.lock
flock -n 9 || { echo "$(date '+%F %T') root-sbin-export: already running"; exit 0; }

[ -L "$OUT" ] && { echo "refuse: $OUT is a symlink" >&2; exit 1; }
install -d -m 0750 -o root -g "$GROUP" "$OUT"
[ "$(stat -c %u "$OUT")" = 0 ] || { echo "refuse: $OUT is not owned by root" >&2; exit 1; }

NEW=$(mktemp -d "$OUT/.snap.XXXXXX")
trap 'rm -rf -- "$NEW"' ERR
n=0
for f in "$SRC"/vault-*; do
  [ -e "$f" ] || continue
  name=${f##*/}
  if [[ ! $name =~ ^vault-[A-Za-z0-9._-]{1,64}$ ]]; then echo "skip, name: $name" >&2; continue; fi
  if [ -L "$f" ] || [ ! -f "$f" ]; then echo "skip, not a regular file: $name" >&2; continue; fi
  if [ "$(stat -c %s "$f")" -gt "$MAX" ]; then echo "skip, over 1 MB: $name" >&2; continue; fi
  install -m 0440 -o root -g "$GROUP" -- "$f" "$NEW/$name"
  n=$((n + 1))
done
# T0004 (2026-11-21): root's own crontab, as crontab-root.txt. FOUND: on 11-19 the root crontab was replaced
# and lost its vault-backup (00:01) and vault-camera-sync (*/5) lines; nothing saved root's crontab, so the
# lost lines had to be rebuilt from the cron journal and nobody saw it for two days. NOW it is copied here,
# backup-meta.sh carries it into Kopia, and config_export.py puts a redacted copy in git, where a lost line
# shows up as a diff. "No crontab" becomes a comment line instead of failing the run.
if ! crontab -l -u root > "$NEW/crontab-root.txt" 2>/dev/null; then echo "# no crontab for root" > "$NEW/crontab-root.txt"; fi
chown root:"$GROUP" "$NEW/crontab-root.txt"; chmod 0440 "$NEW/crontab-root.txt"
# SHA256SUMS now always exists (it covers crontab-root.txt even when there are no vault-* files).
names=(crontab-root.txt)
for p in "$NEW"/vault-*; do [ -e "$p" ] && names+=("${p##*/}"); done
(cd "$NEW" && sha256sum -- "${names[@]}" > SHA256SUMS)
chown root:"$GROUP" "$NEW/SHA256SUMS"; chmod 0440 "$NEW/SHA256SUMS"
chown root:"$GROUP" "$NEW"; chmod 0750 "$NEW"

old=$(readlink "$OUT/current" 2>/dev/null || true)
rm -f -- "$OUT/.current.tmp"
ln -s -- "${NEW##*/}" "$OUT/.current.tmp"
mv -T -- "$OUT/.current.tmp" "$OUT/current"      # the one atomic step
trap - ERR
for d in "$OUT"/.snap.*; do                        # the old snapshot and any left by a crashed run
  [ "${d##*/}" = "${NEW##*/}" ] || rm -rf -- "$d"
done
echo "$(date '+%F %T') root-sbin-export: $n files (old ${old:-none} -> ${NEW##*/})"
