#!/usr/bin/env bash
# msdee-nightly.sh (2026-12-21, plan G7; Jason: "cron jobs update dependencies and containers and apt and firmware all
# at something like 1 am, with weekly checks ... a way to report and reboot after updating and giving a status of oks").
#
# Runs as root at 01:00 Pacific (/etc/cron.d/msdee-maint). Installed copy: /usr/local/sbin/msdee-nightly (root-owned,
# so the cron never runs a file a normal user can edit). Source of truth: D:\scratchpad\nuc\session-2026-12-21\msdee-pdf\maint\.
#   1. apt upgrade (keeps existing config files)
#   2. tag every running image as :before-YYYYMMDD (rollback point), pull new images, rebuild the app (--pull = new
#      python base + pip deps), up -d
#   3. health checks; any failure -> roll back to the :before tags, up -d, check again
#   4. reboot only when /var/run/reboot-required; @reboot runs "--after-boot" = health checks again, then the report
#   5. writes /mnt/pat-usb/papers/maint.json; the NUC reads it (GET /api/maint, Jason only) and emails ONE note in PST
# Firmware is NOT here: it stays on the NUC's Sunday 03:23 ET run (one owner per job).
# Old :before tags older than 14 days are removed (images in use are never removed: docker refuses).
set -uo pipefail
export DEBIAN_FRONTEND=noninteractive PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin
APP=/home/user/print-dammit
OUT=/mnt/pat-usb/papers/maint.json
LOGD=/mnt/pat-usb/papers/maint
STATE=/var/lib/msdee-maint
mkdir -p "$LOGD" "$STATE"
DAY=$(date +%Y%m%d)
LOG="$LOGD/$DAY.log"
[ "${1:-}" = "--check" ] || exec >>"$LOG" 2>&1
STEPS="$STATE/steps.jsonl"
step() { # name ok(0/1) detail
  python3 -c 'import json,sys;print(json.dumps({"step":sys.argv[1],"ok":sys.argv[2]=="1","detail":sys.argv[3][:300]}))' \
    "$1" "$2" "$3" >>"$STEPS"
  echo "[$(date +%T)] $1: $([ "$2" = 1 ] && echo OK || echo FAIL) $3"
}
dc() { docker compose --project-directory "$APP" -f "$APP/compose.yml" "$@"; }

health() { # prints failures, returns count
  local bad=0 n
  mountpoint -q /mnt/pat-usb || { echo "USB drive not mounted"; bad=$((bad+1)); }
  for s in $(dc config --services); do
    n=$(docker inspect -f '{{.State.Status}}/{{if .State.Health}}{{.State.Health.Status}}{{else}}none{{end}}' "$s" 2>/dev/null)
    case "$n" in running/healthy|running/none) ;; *) echo "container $s is ${n:-missing}"; bad=$((bad+1));; esac
  done
  # the app answers only the NUC; from here a 403 "front door" reply still proves it is up
  n=$(curl -s -m 10 -o /dev/null -w '%{http_code}' http://127.0.0.1:8790/api/find?q=va)
  [ "$n" = 403 ] || { echo "app answered $n (want 403 from localhost)"; bad=$((bad+1)); }
  n=$(docker exec printdammit python3 -c 'import find;print(find.db().execute("select count(*) from pages").fetchone()[0])' 2>&1)
  [[ "$n" =~ ^[0-9]+$ && "$n" -gt 0 ]] || { echo "Find index not readable: ${n:0:80}"; bad=$((bad+1)); }
  n=$(curl -s -m 15 -o /dev/null -w '%{http_code}' http://127.0.0.1:3000/health)
  [ "$n" = 200 ] || { echo "PDF maker (gotenberg) answered $n"; bad=$((bad+1)); }
  lpstat -r >/dev/null 2>&1 || { echo "printing system (CUPS) not running"; bad=$((bad+1)); }
  return $bad
}

finish() { # writes maint.json from the steps
  python3 - "$OUT" "$STEPS" "$DAY" "${1:-}" <<'PY'
import json, sys, time, os
out, steps, day, note = sys.argv[1:]
rows = [json.loads(l) for l in open(steps)] if os.path.exists(steps) else []
d = {"day": day, "finished": int(time.time()), "ok": all(r["ok"] for r in rows) and bool(rows),
     "failed": [r for r in rows if not r["ok"]], "steps": rows, "note": note}
tmp = out + ".tmp"; json.dump(d, open(tmp, "w"), indent=1); os.replace(tmp, out)
PY
}

if [ "${1:-}" = "--check" ]; then             # health only, prints to the terminal; changes nothing
  f=$(health); [ -z "$f" ] && echo "all checks pass" || echo "$f"
  exit 0
fi

if [ "${1:-}" = "--after-boot" ]; then
  [ -f "$STATE/rebooting" ] || exit 0
  rm -f "$STATE/rebooting"
  sleep 120                                   # containers + USB come up
  f=$(health); [ -z "$f" ] && step "after reboot" 1 "all checks pass" || step "after reboot" 0 "$(echo "$f" | paste -sd ';')"
  finish "rebooted"
  exit 0
fi

: >"$STEPS"
echo "==== msdee nightly $(date)"

# 1. apt
if apt-get update -q >/dev/null 2>&1 && apt-get -y -q -o Dpkg::Options::=--force-confold upgrade >"$STATE/apt.out" 2>&1; then
  step "system updates (apt)" 1 "$(grep -Eo '^[0-9]+ upgraded' "$STATE/apt.out" || echo 'done')"
else
  step "system updates (apt)" 0 "$(tail -2 "$STATE/apt.out" | paste -sd ' ')"
fi

# 2. containers: rollback tags, pull, rebuild with fresh base + deps, start
declare -A WAS
for s in $(dc config --services); do
  img=$(docker inspect -f '{{.Config.Image}}' "$s" 2>/dev/null) || continue
  id=$(docker inspect -f '{{.Image}}' "$s")
  WAS[$img]=$id
  docker image tag "$id" "${img%%:*}:before-$DAY"
done
before=$(for i in "${!WAS[@]}"; do echo "$i ${WAS[$i]}"; done)
if dc pull -q --ignore-buildable >"$STATE/pull.out" 2>&1 && dc build --pull -q >"$STATE/build.out" 2>&1 && dc up -d >"$STATE/up.out" 2>&1; then
  changed=0
  for i in "${!WAS[@]}"; do
    [ "$(docker image inspect -f '{{.Id}}' "$i" 2>/dev/null)" != "${WAS[$i]}" ] && changed=$((changed+1))
  done
  step "app + containers updated" 1 "$changed of ${#WAS[@]} images new"
else
  step "app + containers updated" 0 "$(tail -2 "$STATE"/pull.out "$STATE"/build.out "$STATE"/up.out 2>/dev/null | grep -v '^==' | paste -sd ' ')"
fi

# 3. health, roll back on failure
sleep 90
f=$(health)
if [ -z "$f" ]; then
  step "health checks" 1 "USB, containers, app, Find, PDF maker, printing all OK"
else
  step "health checks" 0 "$(echo "$f" | paste -sd ';')"
  while read -r img id; do [ -n "$img" ] && docker image tag "$id" "$img"; done <<<"$before"
  dc up -d --no-build >>"$STATE/up.out" 2>&1
  sleep 90
  f=$(health)
  [ -z "$f" ] && step "rolled back to yesterday's containers" 1 "working again" \
              || step "rolled back to yesterday's containers" 0 "still failing: $(echo "$f" | paste -sd ';')"
fi

# old rollback tags (>14 days)
docker images --format '{{.Repository}}:{{.Tag}}' | grep -E ':before-[0-9]{8}$' | while read -r t; do
  d=${t##*:before-}; [ "$d" -lt "$(date -d '14 days ago' +%Y%m%d)" ] && docker rmi "$t" >/dev/null 2>&1
done
docker image prune -f >/dev/null 2>&1
find "$LOGD" -name '*.log' -mtime +30 -delete

# 4. reboot if needed
if [ -f /var/run/reboot-required ]; then
  step "restart needed" 1 "$(cat /var/run/reboot-required.pkgs 2>/dev/null | paste -sd ' ' | cut -c1-120)"
  touch "$STATE/rebooting"
  finish "rebooting"
  sync; sleep 2; systemctl reboot
  exit 0
fi
finish ""
