#!/usr/bin/env bash
# Copy the cleaned music library (NAS Music/Library, what Jellyfin uses) to the laptop's Music folder.
# Jason 12-23: old laptop music deleted first; only the clean, de-duplicated files go over, before Vegas.
# Route: the PC reads the NAS over its own SMB login and streams tar batches to the laptop over ssh
# (Tailscale, port 850). No NAS password goes to the laptop (auto mode refused that, 12-23).
# Resumable: each run lists what the laptop already has (path + size) and sends only missing or
# different files, ~300 files per batch; a dropped batch is just sent again on the next run.
set -u
export PATH="/usr/bin:/mingw64/bin:$PATH"   # detached Git bash starts without the Git PATH (find = Windows find.exe)
SRC="//192.168.1.68/Music/Library"
LAP="USER@100.64.0.19"
DEST='C:\Users\USER\Music'
W="$(dirname "$0")"
LOG="$W/copy.log"
SSH=(ssh -p 850 -o LogLevel=ERROR -o ServerAliveInterval=30 -o ConnectTimeout=30 "$LAP")
say() { echo "$(date '+%F %T') $*" | tee -a "$LOG"; }

for pass in 1 2 3 4 5 6; do
  # listing comes from the NUC (same Library on a local CIFS mount; listing over the PC's SMB took >12 min)
  ssh server@100.64.0.10 "cd /mnt/vault/abyss-mounts/nas/music && find . -type f -printf '%P\t%s\n'" | sort > "$W/src.tsv"
  "${SSH[@]}" "powershell -NoProfile -c \"\$r='$DEST\\'; Get-ChildItem -LiteralPath '$DEST' -Recurse -File -Force | ? Name -ne 'desktop.ini' | % { \$_.FullName.Substring(\$r.Length).Replace('\\','/') + [char]9 + \$_.Length }\"" \
    | tr -d '\r' | sort > "$W/dst.tsv" || { say "pass $pass: could not list laptop, retry in 5 min"; sleep 300; continue; }
  comm -23 "$W/src.tsv" "$W/dst.tsv" | cut -f1 > "$W/todo.txt"
  n=$(wc -l < "$W/todo.txt")
  say "pass $pass: $(wc -l < "$W/src.tsv") on NAS, $(wc -l < "$W/dst.tsv") on laptop, $n to send"
  [ "$n" -eq 0 ] && { say "DONE: laptop matches the NAS Library"; exit 0; }
  split -l 300 "$W/todo.txt" "$W/batch."
  for b in "$W"/batch.*; do
    if (cd "$SRC" && tar -cf - -T "$b") | "${SSH[@]}" "tar -xf - -C \"$DEST\""; then
      say "sent $(wc -l < "$b") files ($(basename "$b"))"
    else
      say "batch $(basename "$b") failed (connection?), will be retried"
    fi
    /bin/rm -f "$b"
  done
done
say "stopped after 6 passes; run again to finish"
