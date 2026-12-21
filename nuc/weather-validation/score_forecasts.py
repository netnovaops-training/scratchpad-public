"""Match forecasts to what happened, then write per-day and per-week accuracy tables to JSON.

Matching: every forecast whose hour has passed (and whose observation has arrived) gets one `outcome` row:
the observed value from the truth station in weather_reference (source order per variable, see TRUTH).
Rain/snow amounts cover an HOUR: a forecast for the hour starting at valid_time is compared with the observation
labelled valid_time + 1 h (METAR/Open-Meteo precipitation is "the hour before").

Scoring (all in JSON for a future scoreboard, local days and ISO weeks of the home timezone):
  continuous variables  MAE, bias, RMSE, n   (wind direction uses the shorter way round the circle)
  rain, snow events     Brier score, hit rate (right call at p >= 0.5), base rate, hits/misses/false alarms
  rain uses the forecast probability where a model gives one (NWS, Open-Meteo best_match); a model that gives
  only an amount is treated as 0 or 1 ("derived": true). Snow is always derived from the amount.
"""
from __future__ import annotations

import json
import os
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

import schema
from common import Db, UTC, naive_utc

DEFAULTS = {"lag_hours": 3, "match_window_days": 14, "scoreboard_days": 120, "rain_threshold_mm": 0.25,
            "snow_threshold_mm": 0.5, "lead_buckets_h": [24, 48, 72]}
CONTINUOUS = ["temperature_c", "dew_point_c", "humidity_pct", "wind_speed_ms", "wind_gust_ms", "wind_dir_deg",
              "cloud_cover_pct", "pressure_hpa"]
HOUR_AMOUNT_VARS = {"precip_prob", "precip_mm", "snowfall_mm"}
# Which weather_reference source answers for which variable, in order (first one that has the hour wins).
TRUTH = {"snowfall_mm": ["openmeteo_archive"], "precip_mm": ["iem_asos", "openmeteo_archive"],
         "precip_prob": ["iem_asos", "openmeteo_archive"]}
DEFAULT_TRUTH = ["iem_asos", "openmeteo_archive"]
DISPLAY = {"temperature_c": ("F", 1.8), "dew_point_c": ("F", 1.8), "wind_speed_ms": ("mph", 2.23694),
           "wind_gust_ms": ("mph", 2.23694)}


def settings(cfg) -> dict:
    s = dict(DEFAULTS)
    s.update(cfg.sect("score"))
    return s


def truth_station(cfg) -> str:
    return cfg.sect("score").get("truth_station") or cfg.stations[0]["id"]


# ---- matching --------------------------------------------------------------------------------------

def _obs_label(var: str, valid: datetime) -> datetime:
    return valid + timedelta(hours=1) if var in HOUR_AMOUNT_VARS else valid


def match_outcomes(cfg, fdb: Db, rdb: Db, now: datetime, batch: int = 2000) -> dict:
    """Insert outcome rows for forecasts that now have an observation. Returns counts."""
    s = settings(cfg)
    until = naive_utc(now) - timedelta(hours=s["lag_hours"])
    since = naive_utc(now) - timedelta(days=s["match_window_days"])
    station = truth_station(cfg)
    cols = sorted(set(schema.VARIABLES.values()))
    obs = {}
    for r in rdb.query(f"SELECT source, obs_time, {', '.join(cols)} FROM obs_hourly "
                       "WHERE station_id=%s AND obs_time >= %s AND obs_time <= %s",
                       (station, since - timedelta(hours=2), until + timedelta(hours=2))):
        obs[(r[0], r[1])] = dict(zip(cols, r[2:]))
    matched = unmatched = 0
    pending = []
    now_naive = naive_utc(now)

    def flush():
        nonlocal matched, pending
        if pending:
            fdb.upsert("outcome", pending, ("forecast_id",), {"observed_value", "observed_source", "matched_at"})
            matched += len(pending)
            pending = []

    stream = list(fdb.stream(
        "SELECT f.id, f.variable, f.valid_time FROM forecast f LEFT JOIN outcome o ON o.forecast_id=f.id "
        "WHERE o.forecast_id IS NULL AND f.valid_time >= %s AND f.valid_time <= %s", (since, until)))
    for fid, var, valid in stream:
        col = schema.VARIABLES.get(var)
        if col is None:
            continue
        label = _obs_label(var, valid)
        hit = None
        for src in TRUTH.get(var, DEFAULT_TRUTH):
            v = (obs.get((src, label)) or {}).get(col)
            if v is not None:
                hit = (float(v), f"{src}:{station}")
                break
        if hit is None:
            unmatched += 1
            continue
        pending.append({"forecast_id": fid, "observed_value": hit[0], "observed_source": hit[1],
                        "matched_at": now_naive})
        if len(pending) >= batch:
            flush()
    flush()
    return {"matched": matched, "waiting": unmatched}


# ---- scoring ------------------------------------------------------------------------------------------

class Acc:
    __slots__ = ("n", "sabs", "serr", "ssq", "sbrier", "tp", "fp", "fn", "tn", "sfc", "derived")

    def __init__(self):
        self.n = 0
        self.sabs = self.serr = self.ssq = self.sbrier = self.sfc = 0.0
        self.tp = self.fp = self.fn = self.tn = 0
        self.derived = False

    def add_cont(self, err: float):
        self.n += 1
        self.sabs += abs(err)
        self.serr += err
        self.ssq += err * err

    def add_event(self, p: float, o: int, derived: bool):
        self.n += 1
        self.sbrier += (p - o) ** 2
        self.sfc += p
        call = p >= 0.5
        if call and o:
            self.tp += 1
        elif call and not o:
            self.fp += 1
        elif o:
            self.fn += 1
        else:
            self.tn += 1
        self.derived = self.derived or derived


def _angle_err(f: float, o: float) -> float:
    return (f - o + 180.0) % 360.0 - 180.0


def lead_label(lead: int, edges: list) -> str:
    lo = 0
    for e in edges:
        if lead < e:
            return f"{lo}-{e}h"
        lo = e
    return f"{lo}h+"


def _fmt(acc: Acc, kind: str, var: str) -> dict:
    out = {"n": acc.n}
    if kind == "continuous":
        mae = acc.sabs / acc.n
        out.update({"mae": round(mae, 3), "bias": round(acc.serr / acc.n, 3), "rmse": round((acc.ssq / acc.n) ** 0.5, 3)})
        if var in DISPLAY:
            unit, k = DISPLAY[var]
            out.update({"mae_display": round(mae * k, 3), "display_unit": unit})
    else:
        pos = acc.tp + acc.fn
        out.update({"brier": round(acc.sbrier / acc.n, 4), "hit_rate": round((acc.tp + acc.tn) / acc.n, 4),
                    "base_rate": round(pos / acc.n, 4), "mean_forecast": round(acc.sfc / acc.n, 4),
                    "tp": acc.tp, "fp": acc.fp, "fn": acc.fn, "tn": acc.tn, "derived": acc.derived})
        if pos:
            out["pod"] = round(acc.tp / pos, 4)
        if acc.tp + acc.fp:
            out["far"] = round(acc.fp / (acc.tp + acc.fp), 4)
    return out


def build_scoreboard(cfg, fdb: Db, now: datetime) -> dict:
    s = settings(cfg)
    tz = ZoneInfo(cfg.timezone)
    start = naive_utc(now) - timedelta(days=s["scoreboard_days"])
    prob_models = {(r[0], r[1]) for r in fdb.query("SELECT DISTINCT source, model FROM forecast WHERE variable='precip_prob'")}
    rain_thr, snow_thr, edges = s["rain_threshold_mm"], s["snow_threshold_mm"], s["lead_buckets_h"]
    daily: dict = {}
    weekly: dict = {}
    total = 0

    def acc(table, period, source, model, variable, lead, kind):
        k = (period, source, model, variable, lead)
        a = table.get(k)
        if a is None:
            a = table[k] = (Acc(), kind)
        return a[0]

    for source, model, var, valid, lead, value, observed in fdb.stream(
            "SELECT f.source, f.model, f.variable, f.valid_time, f.lead_hours, f.value, o.observed_value "
            "FROM forecast f JOIN outcome o ON o.forecast_id=f.id WHERE f.valid_time >= %s AND f.valid_time <= %s",
            (start, naive_utc(now))):
        total += 1
        local = valid.replace(tzinfo=UTC).astimezone(tz)
        day = local.date()
        iso = day.isocalendar()
        week = f"{iso[0]}-W{iso[1]:02d}"
        ll = lead_label(lead, edges)
        samples = []
        if var in CONTINUOUS:
            err = _angle_err(value, observed) if var == "wind_dir_deg" else value - observed
            samples.append(("continuous", var, err))
        elif var == "precip_prob":
            if (source, model) in prob_models:
                samples.append(("event", "rain", (value, int(observed >= rain_thr), False)))
        elif var == "precip_mm":
            if (source, model) not in prob_models:
                samples.append(("event", "rain", (1.0 if value >= rain_thr else 0.0, int(observed >= rain_thr), True)))
        elif var == "snowfall_mm":
            samples.append(("event", "snow", (1.0 if value >= snow_thr else 0.0, int(observed >= snow_thr), True)))
        for kind, name, payload in samples:
            for table, period in ((daily, day.isoformat()), (weekly, week)):
                a = acc(table, period, source, model, name, ll, kind)
                if kind == "continuous":
                    a.add_cont(payload)
                else:
                    a.add_event(*payload)

    def rows(table, label, extra=None):
        out = []
        for (period, source, model, name, ll), (a, kind) in sorted(table.items()):
            r = {label: period, "source": source, "model": model, "variable": name, "lead": ll}
            if extra:
                r.update(extra(period))
            r.update(_fmt(a, kind, name))
            out.append(r)
        return out

    def week_start(w: str) -> dict:
        y, n = w.split("-W")
        return {"week_start": date.fromisocalendar(int(y), int(n), 1).isoformat()}

    return {
        "generated_at": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "timezone": cfg.timezone,
        "truth_station": truth_station(cfg),
        "window": {"from": start.strftime("%Y-%m-%d"), "to": naive_utc(now).strftime("%Y-%m-%d")},
        "matched_forecasts": total,
        "definitions": {
            "day": "local calendar day of the hour the forecast is for", "week": "ISO week of that day",
            "lead": "hours between issue time and the hour forecast for",
            "continuous": "mae/bias/rmse in SI units (C, m/s, %, hPa, degrees); mae_display in F or mph where set; bias = forecast - observed",
            "rain": f"event = observed hour precipitation >= {rain_thr} mm; probability forecasts used where a model gives one, otherwise derived 0/1 from the amount",
            "snow": f"event = observed hour snowfall >= {snow_thr} mm; always derived 0/1 from the forecast amount",
            "brier": "mean squared error of the probability (lower is better, 0 perfect)",
            "hit_rate": "share of hours where (p >= 0.5) matched the outcome", "pod": "hits / observed events",
            "far": "false alarms / forecast events",
            "observation": "weather_reference at the truth station; rain from iem_asos (open-meteo as fallback), snow from open-meteo archive",
        },
        "daily": rows(daily, "date"),
        "weekly": rows(weekly, "week", week_start),
    }


def write_json(path: str, data: dict) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=1, sort_keys=False)
    os.replace(tmp, path)


def run_score(cfg, fdb: Db, rdb: Db, *, now: datetime | None = None, out_path: str | None = None) -> dict:
    now = now or datetime.now(UTC)
    out_path = out_path or os.path.join(cfg.export_root, "scoreboard", "scoreboard.json")
    fdb.open()
    rdb.open()
    try:
        schema.ensure(fdb, "forecast")
        m = match_outcomes(cfg, fdb, rdb, now)
        board = build_scoreboard(cfg, fdb, now)
    finally:
        fdb.close()
        rdb.close()
    board["matching"] = m
    write_json(out_path, board)
    return {"matched_now": m["matched"], "waiting": m["waiting"], "in_board": board["matched_forecasts"],
            "daily_rows": len(board["daily"]), "weekly_rows": len(board["weekly"]), "path": out_path}
