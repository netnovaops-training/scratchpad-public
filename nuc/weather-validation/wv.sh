#!/usr/bin/env bash
# wv.sh  build | unit | test | init-secrets | up | down | status | run <command...> | logs [service]
#
#   build          build the image (weather-validation)
#   unit           fast tests, no database, no network
#   test           full check in throwaway containers (project wv-test): real garden schema, fresh databases,
#                  pytest, one small REAL fetch of everything for 3 days, scoring + Parquet export, loop services,
#                  hardening, no secrets in logs. Everything is removed afterwards.
#   init-secrets   make secrets/ (random database passwords, client login files). Never prints them.
#   up / down      start / stop the two databases and the three services by hand (NO restart policy anywhere)
#   status         container state and the last log line of each
#   run <cmd...>   one-shot command in the right service, e.g.  run reference once | run forecast once |
#                  run score | run export --csv | run export --full | run discover | run import-model /export/model.json
#   logs [svc]     last log lines
#
# Needs docker (with compose) and bash. Prints PASS/FAIL one-liners, details go to logs/.
#   SECRETS_DIR  (default ./secrets)   EXPORT_DIR (default ./export, shared with the nightly service)
#   WEATHER_CONTACT goes into the client files at init-secrets time (or edit secrets/contact.txt and run init-secrets again)
#   WI_PARKED_SCHEMA  garden schema used by `test`, read only (default /d/_parked/Robin-Garden-for-all/db/schema.sql)
set -u
HERE="$(cd "$(dirname "$0")" && pwd)"
cd "$HERE" || exit 2
export MSYS_NO_PATHCONV=1
IMG=weather-validation
TIMG=weather-validation-test
LOGDIR="$HERE/logs"; mkdir -p "$LOGDIR"
SCHEMA="${WI_PARKED_SCHEMA:-/d/_parked/Robin-Garden-for-all/db/schema.sql}"
SD="${SECRETS_DIR:-$HERE/secrets}"      # unix-style paths for this script's own file work
ED="${EXPORT_DIR:-$HERE/export}"

hp() { if command -v cygpath >/dev/null 2>&1; then cygpath -w "$1"; else printf '%s' "$1"; fi; }   # for docker run -v
cm() { if command -v cygpath >/dev/null 2>&1; then cygpath -m "$1"; else printf '%s' "$1"; fi; }   # for compose env (D:/dir)
setdirs() { export SECRETS_DIR="$(cm "$SD")" EXPORT_DIR="$(cm "$ED")"; }
pass() { echo "PASS $*"; }
fail() { echo "FAIL $*"; }
need_docker() { docker info >/dev/null 2>&1 || { fail "docker is not running"; exit 2; }; }
rnd() { head -c 24 /dev/urandom | od -An -tx1 | tr -d ' \n'; }
dc() { docker compose "$@"; }

cmd_build() {
  need_docker
  if docker build -q -t "$IMG" . >"$LOGDIR/build.log" 2>&1; then pass "build image=$IMG"; else fail "build (logs/build.log)"; return 1; fi
}

cmd_unit() {
  need_docker
  docker build -q --target test -t "$TIMG" . >"$LOGDIR/build-test.log" 2>&1 || { fail "unit: build (logs/build-test.log)"; return 1; }
  docker run --rm --network none --read-only --tmpfs /tmp:rw,size=16m --cap-drop ALL --security-opt no-new-privileges "$TIMG" tests >"$LOGDIR/unit.log" 2>&1
  local rc=$? last; last="$(tail -n 1 "$LOGDIR/unit.log")"
  [ $rc -eq 0 ] && pass "unit $last" || fail "unit $last (logs/unit.log)"
  return $rc
}

# make_secrets <dir>: random passwords (kept if present) and the client login files. Never prints anything.
make_secrets() {
  local d="$1" f
  mkdir -p "$d"
  for f in ref_root ref_pw fc_root fc_pw; do [ -f "$d/$f.txt" ] || printf '%s' "$(rnd)" >"$d/$f.txt"; done
  [ -f "$d/contact.txt" ] || printf '%s' "${WEATHER_CONTACT:-your-email@example.org}" >"$d/contact.txt"
  local contact refpw fcpw; contact="$(cat "$d/contact.txt")"; refpw="$(cat "$d/ref_pw.txt")"; fcpw="$(cat "$d/fc_pw.txt")"
  printf 'REF_DB_HOST=reference-db\nREF_DB_USER=wv_ref\nREF_DB_PASSWORD=%s\nREF_DB_NAME=weather_reference\nWEATHER_CONTACT=%s\n' "$refpw" "$contact" >"$d/ref_client.env"
  printf 'FC_DB_HOST=forecast-db\nFC_DB_USER=wv_fc\nFC_DB_PASSWORD=%s\nFC_DB_NAME=forecast_log\nWEATHER_CONTACT=%s\n' "$fcpw" "$contact" >"$d/fc_client.env"
  { cat "$d/ref_client.env"; grep -v '^WEATHER_CONTACT' "$d/fc_client.env"
    if [ -f "$d/garden_ro.env" ]; then cat "$d/garden_ro.env"; fi; } >"$d/nightly_client.env"
  chmod 644 "$d"/*.env "$d"/*.txt 2>/dev/null     # containers run as uid 10001 / mysql; the folder is git-ignored
  return 0
}

cmd_init_secrets() {
  make_secrets "$SD" && pass "init-secrets in $SD (set the contact in contact.txt and re-run; optional garden_ro.env with GARDEN_DB_HOST/USER/PASSWORD/NAME enables the garden export)"
}

cmd_up() {
  need_docker; setdirs
  [ -f "$SD/ref_client.env" ] || { fail "no secrets: run ./wv.sh init-secrets first"; return 2; }
  cmd_build || return 1
  mkdir -p "$ED"
  dc up -d --no-build && pass "up (databases + reference-loader + forecast-logger + nightly; no restart policy)" || { fail "up"; return 1; }
}

cmd_down() { need_docker; setdirs; dc down --remove-orphans >/dev/null 2>&1; pass "down (data volumes kept; 'docker compose down -v' deletes them)"; }

cmd_status() {
  need_docker
  local c st
  for c in wv-reference-db wv-forecast-db wv-reference-loader wv-forecast-logger wv-nightly; do
    st="$(docker inspect -f '{{.State.Status}} health={{if .State.Health}}{{.State.Health.Status}}{{else}}none{{end}}' "$c" 2>/dev/null)" || { echo "$c: not running"; continue; }
    echo "$c: $st | $(docker logs --tail 1 "$c" 2>&1 | cut -c1-200)"
  done
}

cmd_logs() { need_docker; setdirs; dc logs --tail 20 ${1:+"$1"}; }

cmd_run() {
  need_docker; setdirs
  [ $# -ge 1 ] || { fail "run needs a command (reference once, forecast once, score, export, ...)"; return 2; }
  [ -f "$SD/ref_client.env" ] || { fail "no secrets: run ./wv.sh init-secrets first"; return 2; }
  local svc=nightly
  case "$1" in reference) svc=reference-loader;; forecast) svc=forecast-logger;; esac   # import-model/score/export/discover: nightly (has /export and every login)
  mkdir -p "$ED"
  docker image inspect "$IMG" >/dev/null 2>&1 || cmd_build || return 1
  dc up -d --no-build reference-db forecast-db >/dev/null 2>&1
  dc run --rm --no-deps "$svc" "$@"
}

# ---------------------------------------------------------------------------------------------------------------
cmd_test() {
  need_docker
  local ts log rc=0
  P=wv-test                                   # global on purpose: the EXIT trap (cleanup) runs after this function has returned
  local DBR=wv-test-reference-db DBF=wv-test-forecast-db DBG=wv-test-garden-db
  ts="$(date +%Y%m%d-%H%M%S)"; log="$LOGDIR/test-$ts.log"; : >"$log"
  TMPD="$HERE/.tmp-test"; SD="$TMPD/secrets"; ED="$TMPD/export"
  export COMPOSE_PROJECT_NAME="$P"; setdirs
  tc() { docker compose -p "$P" -f compose.yml -f compose.test.yml "$@"; }
  cleanup() { tc down -v --remove-orphans >/dev/null 2>&1; docker rm -f wv-test-pytest >/dev/null 2>&1; rm -rf "$TMPD"; }
  trap cleanup EXIT
  cleanup; mkdir -p "$SD" "$ED"
  [ -f "$SCHEMA" ] || { fail "test: garden schema not found at $SCHEMA"; return 2; }

  cmd_build || return 1
  docker build -q --target test -t "$TIMG" . >>"$log" 2>&1 || { fail "test: build test image"; return 1; }

  # secrets for the throwaway run (random; never printed)
  export WEATHER_CONTACT="local-test-no-reply"
  printf '%s' "$(rnd)" >"$SD/garden_root.txt"
  local gro gad; gro="$(rnd)"; gad="$(rnd)"
  printf 'GARDEN_DB_HOST=garden-test-db\nGARDEN_DB_USER=garden_ro\nGARDEN_DB_PASSWORD=%s\nGARDEN_DB_NAME=juns_garden_db\n' "$gro" >"$SD/garden_ro.env"
  make_secrets "$SD"
  local refpw fcpw; refpw="$(cat "$SD/ref_pw.txt")"; fcpw="$(cat "$SD/fc_pw.txt")"
  local common; common="$(printf 'REF_DB_HOST=reference-db\nREF_DB_USER=wv_ref\nREF_DB_PASSWORD=%s\nREF_DB_NAME=weather_reference\nFC_DB_HOST=forecast-db\nFC_DB_USER=wv_fc\nFC_DB_PASSWORD=%s\nFC_DB_NAME=forecast_log\n' "$refpw" "$fcpw")"
  printf '%s\nGARDEN_DB_HOST=garden-test-db\nGARDEN_DB_USER=garden_ro\nGARDEN_DB_PASSWORD=%s\nGARDEN_DB_NAME=juns_garden_db\nWEATHER_CONTACT=local-test-no-reply\n' "$common" "$gro" >"$SD/pytest.env"
  printf '%s\nGARDEN_DB_HOST=garden-test-db\nGARDEN_DB_USER=gadmin\nGARDEN_DB_PASSWORD=%s\nGARDEN_DB_NAME=juns_garden_db\n' "$common" "$gad" >"$SD/admin.env"
  chmod 644 "$SD"/* 2>/dev/null

  # the three databases on a private internal network, nothing published
  tc up -d reference-db forecast-db garden-test-db >>"$log" 2>&1 || { fail "test: start databases"; return 1; }
  local i ok=0 h=""
  for i in $(seq 1 90); do
    h="$(docker inspect -f '{{.State.Health.Status}}' "$DBR" "$DBF" "$DBG" 2>/dev/null | sort -u | tr '\n' ' ')"
    [ "$h" = "healthy " ] && { ok=1; break; }
    sleep 2
  done
  [ $ok = 1 ] || { fail "test: databases not healthy ($h)"; return 1; }
  local groot; groot="$(cat "$SD/garden_root.txt")"
  docker exec -i -e MYSQL_PWD="$groot" "$DBG" mariadb -uroot <"$SCHEMA" >>"$log" 2>&1 || { fail "test: loading the real garden schema"; return 1; }
  docker exec -i -e MYSQL_PWD="$groot" "$DBG" mariadb -uroot >>"$log" 2>&1 <<SQL || { fail "test: garden logins"; return 1; }
CREATE USER 'garden_ro'@'%' IDENTIFIED BY '$gro';
GRANT SELECT ON juns_garden_db.weather TO 'garden_ro'@'%';
CREATE USER 'gadmin'@'%' IDENTIFIED BY '$gad';
GRANT ALL ON juns_garden_db.* TO 'gadmin'@'%';
SQL
  local tables; tables="$(docker exec -e MYSQL_PWD="$groot" "$DBG" mariadb -uroot -N -e 'select count(*) from information_schema.tables where table_schema="juns_garden_db"')"
  pass "test: 3 throwaway databases up (reference, forecast, garden stand-in with the real schema: $tables tables)"

  # 1. unit + database tests on the private network only (no internet: nothing can reach a real API)
  docker run --name wv-test-pytest --network "${P}_db" --read-only --tmpfs /tmp:rw,size=32m --cap-drop ALL --security-opt no-new-privileges \
    -e WEATHER_SECRETS_FILE=/run/secrets/pytest.env -e WV_TEST_ADMIN_SECRETS=/run/secrets/admin.env \
    -v "$(hp "$SD/pytest.env"):/run/secrets/pytest.env:ro" -v "$(hp "$SD/admin.env"):/run/secrets/admin.env:ro" \
    "$TIMG" tests >"$LOGDIR/pytest-$ts.log" 2>&1
  local prc=$? plast; plast="$(tail -n 1 "$LOGDIR/pytest-$ts.log")"
  docker rm -f wv-test-pytest >/dev/null 2>&1
  if [ $prc -eq 0 ] && ! echo "$plast" | grep -q skipped; then pass "test: pytest $plast"; else fail "test: pytest $plast (logs/pytest-$ts.log)"; rc=1; fi

  # 2. ONE REAL small fetch of everything configured: last 3 days hourly / 10 days daily, throwaway databases only
  q() { docker exec -e MYSQL_PWD="$1" "$2" mariadb -uroot -N -D "$3" -e "$4"; }
  local rroot froot; rroot="$(cat "$SD/ref_root.txt")"; froot="$(cat "$SD/fc_root.txt")"
  qr() { q "$rroot" "$DBR" weather_reference "$1"; }
  qf() { q "$froot" "$DBF" forecast_log "$1"; }
  qr "DELETE FROM obs_hourly; DELETE FROM obs_daily; DELETE FROM load_state" >/dev/null 2>&1
  REF_DAILY_DAYS=10 REF_HOURLY_DAYS=3 tc run --rm --no-deps reference-loader reference once >"$TMPD/ref1.out" 2>&1
  local r1=$? l1; l1="$(grep -E ' (PASS|FAIL) ' "$TMPD/ref1.out" | tail -n 1)"; cat "$TMPD/ref1.out" >>"$log"
  local hh dd ss; hh="$(qr 'select count(*) from obs_hourly')"; dd="$(qr 'select count(*) from obs_daily')"; ss="$(qr 'select count(*) from station')"
  if [ $r1 -eq 0 ] && [ "${hh:-0}" -ge 100 ] && [ "${dd:-0}" -ge 20 ]; then pass "test: real reference fetch hourly=$hh daily=$dd stations=$ss | $(echo "$l1" | cut -d' ' -f2-)"; else fail "test: real reference fetch rc=$r1 hourly=${hh:-?} daily=${dd:-?} | $l1"; rc=1; fi
  local srcs; srcs="$(qr "select group_concat(distinct source order by source) from (select source from obs_hourly union all select source from obs_daily) x")"
  [ "$srcs" = "ghcnd,iem_asos,openmeteo_archive" ] && pass "test: all three reference sources delivered ($srcs)" || { fail "test: sources delivered: $srcs"; rc=1; }
  local bad; bad="$(qr "select count(*) from obs_hourly where (temperature_c is not null and (temperature_c<-50 or temperature_c>50)) or (humidity_pct is not null and (humidity_pct<0 or humidity_pct>100)) or (pressure_hpa is not null and (pressure_hpa<850 or pressure_hpa>1100)) or (wind_speed_ms is not null and (wind_speed_ms<0 or wind_speed_ms>60))")"
  [ "${bad:-1}" = 0 ] && pass "test: stored reference values in plausible ranges" || { fail "test: $bad implausible reference rows"; rc=1; }
  qr "select station_id, source, count(*), min(obs_time), max(obs_time) from obs_hourly group by 1,2" >>"$log" 2>&1
  REF_DAILY_DAYS=10 REF_HOURLY_DAYS=3 tc run --rm --no-deps reference-loader reference once >"$TMPD/ref2.out" 2>&1
  local r2=$? hh2 dd2 dup; hh2="$(qr 'select count(*) from obs_hourly')"; dd2="$(qr 'select count(*) from obs_daily')"
  dup="$(qr 'select count(*)-count(distinct station_id,source,obs_time) from obs_hourly')"; cat "$TMPD/ref2.out" >>"$log"
  if [ $r2 -eq 0 ] && [ "$hh2" -ge "$hh" ] && [ "$hh2" -le $((hh + 12)) ] && [ "$dd2" -le $((dd + 12)) ] && [ "$dup" = 0 ]; then
    pass "test: second reference run incremental (hourly $hh -> $hh2, daily $dd -> $dd2, duplicates $dup)"
  else fail "test: second reference run rc=$r2 hourly $hh -> $hh2 daily $dd -> $dd2 dup=$dup"; rc=1; fi

  tc run --rm --no-deps forecast-logger forecast once >"$TMPD/fc1.out" 2>&1
  local f1=$? lf; lf="$(grep -E ' (PASS|FAIL) ' "$TMPD/fc1.out" | tail -n 1)"; cat "$TMPD/fc1.out" >>"$log"
  local fn fm; fn="$(qf "select count(*) from forecast")"; fm="$(qf "select group_concat(distinct concat(source,'/',model) order by 1) from forecast")"
  if [ $f1 -eq 0 ] && [ "${fn:-0}" -ge 500 ]; then pass "test: real forecast fetch rows=$fn models=$fm | $(echo "$lf" | cut -d' ' -f2-)"; else fail "test: real forecast fetch rc=$f1 rows=${fn:-?} | $lf"; rc=1; fi
  tc run --rm --no-deps forecast-logger forecast once >"$TMPD/fc2.out" 2>&1
  local fn2 fdup; fn2="$(qf "select count(*) from forecast")"; fdup="$(qf 'select count(*)-count(distinct source,model,location,variable,issue_time,valid_time) from forecast')"
  if [ "$fn2" -le $((fn + 600)) ] && [ "$fdup" = 0 ]; then pass "test: second forecast run adds only new rows ($fn -> $fn2), duplicates $fdup"; else fail "test: second forecast run $fn -> $fn2 dup=$fdup"; rc=1; fi

  # 3. plumbing check of scoring on REAL observations: move the just-logged forecasts 2 days back so they meet
  #    observations that exist. The accuracy numbers are meaningless; this only proves real data flows end to end.
  qf "UPDATE forecast SET issue_time=issue_time - INTERVAL 2 DAY, valid_time=valid_time - INTERVAL 2 DAY" >/dev/null 2>&1
  tc run --rm --no-deps nightly score >"$TMPD/score.out" 2>&1
  local sr=$? sl; sl="$(grep -E ' (PASS|FAIL) ' "$TMPD/score.out" | tail -n 1)"; cat "$TMPD/score.out" >>"$log"
  local oc; oc="$(qf 'select count(*) from outcome')"
  if [ $sr -eq 0 ] && [ "${oc:-0}" -ge 100 ] && python -c "import json,sys;d=json.load(open(sys.argv[1]));assert d['daily'] and d['weekly'] and d['definitions']" "$(hp "$ED/scoreboard/scoreboard.json")" 2>>"$log"; then
    pass "test: scoring plumbing on real data (outcomes=$oc, scoreboard.json valid) | $(echo "$sl" | cut -d' ' -f2-5)"
  else fail "test: scoring plumbing rc=$sr outcomes=${oc:-?} | $sl"; rc=1; fi

  # 4. Parquet export (+CSV) of all three, including the read-only garden stand-in
  q "$groot" "$DBG" juns_garden_db "INSERT INTO weather (obs_time, location, source, temperature, humidity) VALUES (NOW(), 'clifton_park', 'nws', 50.5, 60)" >/dev/null 2>&1
  tc run --rm --no-deps nightly export --csv >"$TMPD/exp.out" 2>&1
  local er=$? el pf layout; el="$(grep -E ' (PASS|FAIL) ' "$TMPD/exp.out" | tail -n 1)"; cat "$TMPD/exp.out" >>"$log"
  pf="$(find "$ED" -name part.parquet | wc -l)"; layout="$(find "$ED" -path '*source=*/station=*/year=*/month=*/part.parquet' | wc -l)"
  if [ $er -eq 0 ] && [ "$pf" -ge 8 ] && [ "$pf" = "$layout" ] && [ -f "$ED/csv/KALB__ghcnd.csv" ] && ls "$ED"/garden_weather/source=nws/station=clifton_park/year=*/month=*/part.parquet >/dev/null 2>&1; then
    pass "test: export wrote $pf parquet files in source/station/year/month layout + csv + garden stand-in | $(echo "$el" | cut -d' ' -f2-)"
  else fail "test: export rc=$er parquet=$pf layout=$layout | $el"; rc=1; fi
  tc run --rm --no-deps nightly export >"$TMPD/exp2.out" 2>&1
  cat "$TMPD/exp2.out" >>"$log"
  if grep -q 'reference_hourly=0written' "$TMPD/exp2.out" && grep -q 'forecasts=0written' "$TMPD/exp2.out"; then pass "test: second export rewrote nothing that had not changed"; else fail "test: second export | $(tail -n 1 "$TMPD/exp2.out")"; rc=1; fi

  # 4b. Jason's model slot: import a small JSON file twice, rows must not double
  printf '{"forecasts":[{"model":"xgb_v1","issue_time":"2026-10-27T06:00:00Z","valid_time":"2026-10-27T10:00:00Z","variable":"precip_prob","value":0.35},{"model":"xgb_v1","issue_time":"2026-10-27T06:00:00Z","valid_time":"2026-10-27T11:00:00Z","variable":"temperature_c","value":12.5}]}' >"$ED/model.json"
  tc run --rm --no-deps nightly import-model /export/model.json >"$TMPD/imp1.out" 2>&1
  tc run --rm --no-deps nightly import-model /export/model.json >"$TMPD/imp2.out" 2>&1
  cat "$TMPD/imp1.out" "$TMPD/imp2.out" >>"$log"
  local jm; jm="$(qf "select count(*) from forecast where source='jason_model'")"
  if [ "$jm" = 2 ] && grep -q 'stored=2 rejected=0' "$TMPD/imp2.out"; then pass "test: jason_model import (2 rows, importing twice stays 2)"; else fail "test: jason_model import rows=$jm | $(tail -n 1 "$TMPD/imp2.out")"; rc=1; fi

  # 5. the three loop services start, report PASS, and are hardened
  export REF_DAILY_DAYS=10 REF_HOURLY_DAYS=3        # keep the first cycle small here too
  tc up -d --no-build reference-loader forecast-logger nightly >>"$log" 2>&1
  local svc seen hard
  for svc in wv-test-reference-loader wv-test-forecast-logger wv-test-nightly; do
    seen=""
    for i in $(seq 1 60); do
      seen="$(docker logs --tail 3 "$svc" 2>&1 | grep -E ' (PASS|FAIL) ' | tail -n 1)"
      [ -n "$seen" ] && break; sleep 3
    done
    if echo "$seen" | grep -q ' PASS '; then pass "test: ${svc#wv-test-} loop first cycle | $(echo "$seen" | cut -d' ' -f2-5)"; else fail "test: $svc | ${seen:-no output}"; rc=1; fi
    hard="$(docker inspect -f 'readonly={{.HostConfig.ReadonlyRootfs}} user={{.Config.User}} ports={{len .NetworkSettings.Ports}} caps={{.HostConfig.CapDrop}} restart={{.HostConfig.RestartPolicy.Name}}' "$svc")"
    echo "$hard" | grep -q 'readonly=true user=10001:10001 ports=0 caps=\[ALL\] restart=no' || { fail "test: hardening $svc $hard"; rc=1; }
  done
  pass "test: hardening checked on 3 services (read-only root, uid 10001, no ports, caps dropped, no restart policy)"
  local dbports; dbports="$(docker port "$DBR"; docker port "$DBF"; docker port "$DBG")"
  if [ -z "$dbports" ]; then pass "test: databases publish no ports"; else fail "test: database ports published"; rc=1; fi
  if docker run --rm --network "${P}_db" alpine:3 sh -c 'wget -q -T 4 -O /dev/null https://api.weather.gov >/dev/null 2>&1 && echo open || echo closed' 2>/dev/null | grep -q closed; then
    pass "test: the database network has no internet"; else fail "test: database network can reach the internet"; rc=1; fi

  # 6. no secret anywhere in the logs
  local leak=0 s c
  for s in ref_pw fc_pw ref_root fc_root; do
    grep -q -F "$(cat "$SD/$s.txt")" "$log" "$LOGDIR/pytest-$ts.log" "$TMPD"/*.out 2>/dev/null && leak=1
    for c in wv-test-reference-loader wv-test-forecast-logger wv-test-nightly; do docker logs "$c" 2>&1 | grep -q -F "$(cat "$SD/$s.txt")" && leak=1; done
  done
  grep -q -F "$gro" "$log" "$LOGDIR/pytest-$ts.log" "$TMPD"/*.out 2>/dev/null && leak=1
  if [ $leak = 0 ]; then pass "test: no password in any log"; else fail "test: a password appeared in a log"; rc=1; fi

  if [ $rc -eq 0 ]; then pass "weather-validation test (log: logs/test-$ts.log)"; else fail "weather-validation test (log: logs/test-$ts.log)"; fi
  return $rc
}

case "${1:-}" in
  build) cmd_build ;;
  unit) cmd_unit ;;
  test) cmd_test ;;
  init-secrets) cmd_init_secrets ;;
  up) cmd_up ;;
  down) cmd_down ;;
  status) cmd_status ;;
  logs) shift; cmd_logs "${1:-}" ;;
  run) shift; cmd_run "$@" ;;
  *) sed -n '2,19p' "$0"; exit 2 ;;
esac
