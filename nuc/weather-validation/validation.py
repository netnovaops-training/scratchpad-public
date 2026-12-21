#!/usr/bin/env python3
"""weather-validation: the comparison side (NOT part of Robin's site).

  reference once|loop        load weather_reference (bounded history, then incremental)
  forecast  once|loop        log NWS + Open-Meteo forecasts into forecast_log
  import-model FILE.json     add forecasts from Jason's model (source jason_model)
  score                      match forecasts to outcomes, write scoreboard.json
  export [--full] [--csv]    monthly Parquet (and CSV) copies of all three tables
  nightly                    loop: score + export once a day
  discover                   list GHCN-Daily stations near home as config snippets
  config-check | healthcheck
Every pass prints ONE line `<utc time> PASS|FAIL key=value ...`. Secrets never appear in output.
"""
from __future__ import annotations

import argparse
import json
import os
import signal
import sys
import threading
import time
from datetime import datetime, timedelta, timezone

import forecast_logger
import reference_loader
from common import ConfigError, Db, DbError, Config, healthy, load_config, write_status
from http_client import Client, HttpError

UTC = timezone.utc


def stamp(now=None) -> str:
    return (now or datetime.now(UTC)).strftime("%Y-%m-%dT%H:%M:%SZ")


def make_client(cfg: Config, **kw) -> Client:
    f = {"delay_seconds": 2.0, "timeout_seconds": 30, "max_retries": 4, "backoff_base_seconds": 2.0,
         "backoff_max_seconds": 120, **cfg.sect("fetch")}
    return Client(cfg.user_agent(), timeout=f["timeout_seconds"], max_retries=f["max_retries"],
                  backoff_base=f["backoff_base_seconds"], backoff_max=f["backoff_max_seconds"],
                  min_interval=f["delay_seconds"], **kw)


def report(cfg: Config, line: str, ok: bool, when) -> None:
    print(line, flush=True)
    write_status(cfg.status_file, ok, when)


def loop(cfg: Config, step, wait_seconds, stop: threading.Event, max_cycles=None) -> int:
    """step() -> (line, ok, when, behind). Collect first, then wait; a failing cycle never ends the loop."""
    cycles = 0
    while not stop.is_set():
        try:
            line, ok, when, behind = step()
        except Exception as e:
            line, ok, when, behind = f"{stamp()} FAIL error=unexpected_{type(e).__name__}", False, datetime.now(UTC), False
        report(cfg, line, ok, when)
        cycles += 1
        if max_cycles is not None and cycles >= max_cycles:
            break
        stop.wait(wait_seconds(ok, behind))
    return 0


def _ref_step(cfg, a):
    res = reference_loader.run_reference(cfg, Db(cfg.need("ref")), make_client(cfg), only_station=a.only_station,
                                         only_job=a.only_job, max_chunks=a.max_chunks)
    return res.line(), res.ok, res.when, res.behind > 0


def _fc_step(cfg, a):
    res = forecast_logger.run_forecast(cfg, Db(cfg.need("fc")), make_client(cfg), only=a.only)
    return res.line(), res.ok, res.when, False


def _score_and_export(cfg, a=None):
    """One nightly pass: returns (line, ok, when, False)."""
    import export_parquet
    import score_forecasts
    t0, now = time.monotonic(), datetime.now(UTC)
    parts, ok = [], True
    try:
        if cfg.fc_db and cfg.ref_db:
            s = score_forecasts.run_score(cfg, Db(cfg.need("fc")), Db(cfg.need("ref")), now=now)
            parts.append(f"matched={s['matched_now']} waiting={s['waiting']} board_rows={s['in_board']}")
        e = export_parquet.run_export(cfg, now=now, csv_copies=bool(cfg.sect("export").get("csv", False)))
        parts.append("export=" + ",".join(f"{k}:{v['written']}w/{v['skipped']}s" for k, v in e["datasets"].items()))
    except (DbError, ValueError, OSError) as ex:
        ok = False
        parts.append(f"error={getattr(ex, 'code', type(ex).__name__)}")
    return f"{stamp(now)} {'PASS' if ok else 'FAIL'} {' '.join(parts)} secs={time.monotonic() - t0:.1f}", ok, now, False


def seconds_until(hour_utc: int, now: datetime) -> float:
    nxt = now.replace(hour=hour_utc, minute=0, second=0, microsecond=0)
    if nxt <= now:
        nxt += timedelta(days=1)
    return (nxt - now).total_seconds()


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="validation.py", description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("reference", "forecast"):
        p = sub.add_parser(name)
        p.add_argument("mode", choices=("once", "loop"))
    sub.choices["reference"].add_argument("--only-station")
    sub.choices["reference"].add_argument("--only-job")
    sub.choices["reference"].add_argument("--max-chunks", type=int)
    sub.choices["forecast"].add_argument("--only", choices=("nws", "open-meteo"))
    m = sub.add_parser("import-model")
    m.add_argument("file")
    sub.add_parser("score")
    e = sub.add_parser("export")
    e.add_argument("--full", action="store_true")
    e.add_argument("--csv", action="store_true")
    e.add_argument("--only", nargs="*")
    sub.add_parser("nightly")
    d = sub.add_parser("discover")
    d.add_argument("--radius-km", type=float, default=50)
    sub.add_parser("config-check")
    h = sub.add_parser("healthcheck")
    h.add_argument("--max-age-hours", type=float, default=30)
    ap.add_argument("--config")
    a = ap.parse_args(argv)
    try:
        cfg = load_config(a.config)
        if a.cmd == "config-check":
            print("OK stations=%d ref_db=%s fc_db=%s garden_db=%s contact=%s" % (
                len(cfg.stations), bool(cfg.ref_db), bool(cfg.fc_db), bool(cfg.garden_db), "set" if cfg.contact else "MISSING"))
            return 0
        if a.cmd == "healthcheck":
            return 0 if healthy(cfg.status_file, a.max_age_hours * 3600) else 1
        if a.cmd in ("reference", "forecast", "discover"):
            cfg.user_agent()
        if a.cmd == "reference":
            cfg.need("ref")
        if a.cmd in ("forecast", "import-model", "score"):
            cfg.need("fc")
        if a.cmd == "score":
            cfg.need("ref")
    except ConfigError as ex:
        print(f"{stamp()} FAIL config={ex}")
        return 2

    stop = threading.Event()
    if a.cmd in ("reference", "forecast", "nightly") and (getattr(a, "mode", "loop") == "loop"):
        for sig in (signal.SIGTERM, signal.SIGINT):
            signal.signal(sig, lambda *_: stop.set())

    if a.cmd == "reference":
        if a.mode == "once":
            line, ok, when, _ = _ref_step(cfg, a)
            report(cfg, line, ok, when)
            return 0 if ok else 1
        s = reference_loader.settings(cfg)
        return loop(cfg, lambda: _ref_step(cfg, a),
                    lambda ok, behind: s["catchup_minutes"] * 60 if (ok and behind) else s["interval_hours"] * 3600, stop)
    if a.cmd == "forecast":
        if a.mode == "once":
            line, ok, when, _ = _fc_step(cfg, a)
            report(cfg, line, ok, when)
            return 0 if ok else 1
        hrs = forecast_logger.settings(cfg)["interval_hours"]
        return loop(cfg, lambda: _fc_step(cfg, a), lambda ok, behind: hrs * 3600, stop)
    if a.cmd == "import-model":
        import forecast_sources
        try:
            stored, bad = forecast_logger.import_model(cfg, Db(cfg.need("fc")), forecast_sources.load_model_file(a.file))
        except (OSError, ValueError, KeyError, DbError) as ex:
            print(f"{stamp()} FAIL import error={getattr(ex, 'code', type(ex).__name__)}")
            return 1
        print(f"{stamp()} {'PASS' if bad == 0 else 'FAIL'} import stored={stored} rejected={bad}")
        return 0 if bad == 0 else 1
    if a.cmd == "score":
        import score_forecasts
        try:
            r = score_forecasts.run_score(cfg, Db(cfg.need("fc")), Db(cfg.need("ref")))
        except (DbError, OSError) as ex:
            print(f"{stamp()} FAIL score error={getattr(ex, 'code', type(ex).__name__)}")
            return 1
        print(f"{stamp()} PASS score matched={r['matched_now']} waiting={r['waiting']} board_forecasts={r['in_board']} "
              f"daily={r['daily_rows']} weekly={r['weekly_rows']} file={r['path']}")
        return 0
    if a.cmd == "export":
        import export_parquet
        try:
            r = export_parquet.run_export(cfg, full=a.full, csv_copies=a.csv or bool(cfg.sect("export").get("csv", False)),
                                          only=a.only)
        except (DbError, ValueError, OSError) as ex:
            print(f"{stamp()} FAIL export error={getattr(ex, 'code', type(ex).__name__)}")
            return 1
        print(f"{stamp()} PASS export " + " ".join(f"{k}={v['written']}written/{v['skipped']}unchanged" for k, v in r["datasets"].items())
              + (f" csv={r['csv_files']}" if "csv_files" in r else ""))
        return 0
    if a.cmd == "nightly":
        hour = int(cfg.sect("nightly").get("hour_utc", 7))

        def step():
            return _score_and_export(cfg)
        # run once at start-up, then daily at hour_utc
        return loop(cfg, step, lambda ok, behind: seconds_until(hour, datetime.now(UTC)), stop)
    if a.cmd == "discover":
        import discover
        from datetime import date
        client = make_client(cfg)
        try:
            ans = client.get_json(discover.search_url(cfg.home_lat, cfg.home_lon, a.radius_km, date.today()))
        except HttpError as ex:
            print(f"{stamp()} FAIL discover error={ex.kind}")
            return 1
        rows = discover.parse_stations(ans, cfg.home_lat, cfg.home_lon, a.radius_km, date.today())
        print(discover.as_toml(rows))
        print(f"{stamp()} PASS discover stations={len(rows)}")
        return 0
    return 2


if __name__ == "__main__":
    sys.exit(main())
