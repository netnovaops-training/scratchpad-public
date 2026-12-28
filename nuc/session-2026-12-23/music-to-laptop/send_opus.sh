#!/usr/bin/env bash
# Send the Opus copy (D:\music-laptop\Library) to the laptop while make_opus.py is still encoding.
# Jason 12-23: "Send them as they encode". Only finished files are sent (encoder writes *.part
# then renames). Each round: list staging, list laptop, tar the difference over ssh port 850
# (no NAS password ever goes to the laptop). Loops until opus.done exists and nothing is left.
# Resumable: just run it again. Log: send.log next to this script.
set -u -o pipefail
export PATH="/usr/bin:/mingw64/bin:$PATH"
W="$(cd "$(dirname "$0")" && pwd)"; LOG="$W/send.log"
STAGE="/d/music-laptop/Library"
LAP="USER@100.64.0.19"; DEST='C:\Users\USER\Music'
SSH=(ssh -p 850 -o LogLevel=ERROR -o ServerAliveInterval=30 -o ConnectTimeout=30 "$LAP")
LIST_PS='$d="C:\Users\USER\Music"; Get-ChildItem -LiteralPath $d -Recurse -File -Force | ? { $_.Name -ne "desktop.ini" -and $_.FullName -notlike "$d\Playlists\*" } | % { $_.FullName.Substring($d.Length+1).Replace("\","/") + "`t" + $_.Length }'
ENC=$(printf '%s' "$LIST_PS" | iconv -t UTF-16LE | base64 -w0)
log(){ echo "$(date '+%F %T') $*" >> "$LOG"; }
log "start"
while :; do
  done_flag=0; [ -f "$W/opus.done" ] && done_flag=1
  (cd "$STAGE" && find . -type f ! -name '*.part' -printf '%P\t%s\n') | LC_ALL=C sort > "$W/stage.tsv"
  "${SSH[@]}" "powershell -NoProfile -EncodedCommand $ENC" | tr -d '\r' | LC_ALL=C sort > "$W/lap.tsv" || { log "list failed, retry in 60s"; sleep 60; continue; }
  LC_ALL=C comm -23 "$W/stage.tsv" "$W/lap.tsv" | cut -f1 > "$W/send.todo"
  n=$(wc -l < "$W/send.todo")
  if [ "$n" -eq 0 ]; then
    [ "$done_flag" -eq 1 ] && { log "ALL SENT"; break; }
    sleep 120; continue
  fi
  log "round: $n files to send"
  rm -f "$W"/sb.*; split -l 200 "$W/send.todo" "$W/sb."
  for b in "$W"/sb.*; do
    if (cd "$STAGE" && tar -cf - -T "$b") | "${SSH[@]}" "tar -xf - -C \"$DEST\""; then
      log "sent $(wc -l < "$b")"
    else
      log "batch failed $(basename "$b"), next round retries"; sleep 30
    fi
  done
done
