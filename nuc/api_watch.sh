#!/usr/bin/env bash
# api_watch.sh NAME PORT SCRIPT
#   Health test for the flock-kept services (notes_api, receipts_api, todo_api). Cron every 5 minutes.
#   If 127.0.0.1:PORT gives no HTTP answer twice in a row (5 minutes apart), kill the process listening there;
#   its *_ensure.sh cron line (flock -n ...) then starts a fresh copy within 5 minutes.
#
# Why (ticket P2-DOC-notes-watchdog-checks-running-answer): the *_ensure.sh scripts only ask "is the lock held".
#   On 2026-11-16 notes_api froze (1024/1024 open files, 1003 of them stock.db, leak fixed 11-20 in stock.py db())
#   while still holding the lock, so the watchdog never restarted it. "Is it running" was the wrong question.
#
# Rules:
#   - Any HTTP code counts as answering (all three answer 403 on / by design; checked 2026-12-11: 8781, 8786, 8788).
#     Only curl's 000 (timeout / refused) is a strike.
#   - Kill only a pid whose command line contains SCRIPT, so a wrong port or a reused port never kills something else.
#   - Log every strike and every kill to ~/api-watch.log. A good day leaves the log empty.
#   - Strike counter: ~/.api-watch-NAME, reset to 0 (never deleted: NUC rule, no rm of a variable path)
#     when the service answers or after a kill.
# Tested 2026-12-11 on a throwaway python http.server (never on the real services): see the ticket note.
set -u
name=${1:?name}; port=${2:?port}; script=${3:?script}
f="$HOME/.api-watch-$name"; log="$HOME/api-watch.log"
code=$(curl -s -o /dev/null -m 5 -w '%{http_code}' "http://127.0.0.1:$port/" 2>/dev/null)
if [ -n "$code" ] && [ "$code" != 000 ]; then
  if [ "$(cat "$f" 2>/dev/null || echo 0)" != 0 ]; then
    echo "[$(date '+%F %T')] $name (port $port) answers again ($code)" >> "$log"; echo 0 > "$f"
  fi
  exit 0
fi
n=$(( $(cat "$f" 2>/dev/null || echo 0) + 1 )); echo "$n" > "$f"
echo "[$(date '+%F %T')] $name (port $port) did not answer, strike $n" >> "$log"
[ "$n" -ge 2 ] || exit 0
pid=$(ss -ltnpH "sport = :$port" 2>/dev/null | grep -o 'pid=[0-9]*' | head -1 | cut -d= -f2)
if [ -z "$pid" ]; then
  echo "[$(date '+%F %T')] $name: nothing listens on $port; the ensure script should start it" >> "$log"
elif ! tr '\0' ' ' < "/proc/$pid/cmdline" 2>/dev/null | grep -qF -- "$script"; then
  echo "[$(date '+%F %T')] $name: pid $pid on $port is not $script; left alone" >> "$log"
else
  # A process stopped with SIGSTOP ignores TERM until continued, so send CONT after TERM, then KILL if still alive.
  kill -TERM "$pid" 2>/dev/null; kill -CONT "$pid" 2>/dev/null; sleep 5
  kill -0 "$pid" 2>/dev/null && kill -KILL "$pid" 2>/dev/null
  echo "[$(date '+%F %T')] $name: killed pid $pid ($script)" >> "$log"
fi
echo 0 > "$f"
