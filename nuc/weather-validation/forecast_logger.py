"""Log forecasts into forecast_log: NWS + Open-Meteo models (+ Jason's model by import). Idempotent upserts."""
from __future__ import annotations

import time
from dataclasses import dataclass, field
from datetime import datetime

import forecast_sources as fs
import schema
from common import Db, DbError, UTC, hour_floor, naive_utc
from http_client import HttpError

DEFAULTS = {"interval_hours": 6, "horizon_hours": 72, "nws": True,
            "openmeteo_models": ["best_match", "gfs_seamless", "ecmwf_ifs025"]}
FC_COLS = {"kind", "value", "unit", "lead_hours"}


def settings(cfg) -> dict:
    s = dict(DEFAULTS)
    s.update(cfg.sect("forecast"))
    return s


def locations(cfg) -> list:
    locs = cfg.raw.get("forecast_location") or [{"name": cfg.home_name, "lat": cfg.home_lat, "lon": cfg.home_lon}]
    return [{"name": str(l["name"]), "lat": float(l["lat"]), "lon": float(l["lon"])} for l in locs]


@dataclass
class SourceResult:
    source: str
    location: str
    rows: int = 0
    issue: datetime | None = None
    error: str | None = None


@dataclass
class FcResult:
    sources: list = field(default_factory=list)
    error: str | None = None
    secs: float = 0.0
    when: datetime = field(default_factory=lambda: datetime.now(UTC))

    @property
    def ok(self) -> bool:
        return not (self.error or any(s.error for s in self.sources))

    def line(self) -> str:
        p = [self.when.strftime("%Y-%m-%dT%H:%M:%SZ"), "PASS" if self.ok else "FAIL",
             f"rows={sum(s.rows for s in self.sources)}"]
        if self.error:
            p.append(f"error={self.error}")
        for s in self.sources:
            p.append(f"{s.source}@{s.location}=" + (f"ERR:{s.error}" if s.error else str(s.rows)))
        issues = [s.issue.strftime("%Y-%m-%dT%H:%MZ") for s in self.sources if s.issue and s.source == "nws"]
        if issues:
            p.append(f"nws_issue={issues[0]}")
        p.append(f"secs={self.secs:.1f}")
        return " ".join(p)


def _safe(e: Exception) -> str:
    if isinstance(e, HttpError):
        return e.kind
    if isinstance(e, DbError):
        return e.code
    if isinstance(e, ValueError):
        return str(e)[:30] or "bad_answer"
    return "unexpected_" + type(e).__name__


def _store(db: Db, rows: list) -> int:
    return db.upsert("forecast", rows, schema.FORECAST_KEY, FC_COLS)


def _log_fetch(db: Db, sr: SourceResult, now: datetime):
    db.execute("INSERT INTO fetch_log (source, location, fetched_at, issue_time, rows_logged, status) "
               "VALUES (%s,%s,%s,%s,%s,%s)",
               (sr.source, sr.location, naive_utc(now), naive_utc(sr.issue) if sr.issue else None, sr.rows,
                sr.error or "ok"))


def run_forecast(cfg, db: Db, client, *, now: datetime | None = None, only: str | None = None) -> FcResult:
    t0 = time.monotonic()
    now = now or datetime.now(UTC)
    s = settings(cfg)
    res = FcResult(when=now)
    try:
        db.open()
        schema.ensure(db, "forecast")
    except DbError as e:
        res.error = e.code
        res.secs = time.monotonic() - t0
        return res
    try:
        for loc in locations(cfg):
            if s["nws"] and only in (None, "nws"):
                sr = SourceResult("nws", loc["name"])
                res.sources.append(sr)
                try:
                    pts = client.get_json(fs.nws_points_url(loc["lat"], loc["lon"]), accept="application/geo+json")
                    grid = client.get_json(fs.nws_grid_url(pts), accept="application/geo+json")
                    sr.issue, rows = fs.nws_rows(grid, loc["name"], s["horizon_hours"])
                    sr.rows = _store(db, rows)
                except (HttpError, DbError, ValueError, KeyError) as e:
                    sr.error = _safe(e)
                except Exception as e:
                    sr.error = _safe(e)
                _try_log(db, sr, now)
            if s["openmeteo_models"] and only in (None, "open-meteo"):
                sr = SourceResult("open-meteo", loc["name"])
                res.sources.append(sr)
                try:
                    models = list(s["openmeteo_models"])
                    data = client.get_json(fs.om_forecast_url(loc["lat"], loc["lon"], models, s["horizon_hours"]))
                    sr.issue = hour_floor(now)
                    sr.rows = _store(db, fs.om_rows(data, loc["name"], models, sr.issue, s["horizon_hours"]))
                except (HttpError, DbError, ValueError, KeyError) as e:
                    sr.error = _safe(e)
                except Exception as e:
                    sr.error = _safe(e)
                _try_log(db, sr, now)
    finally:
        db.close()
    res.secs = time.monotonic() - t0
    return res


def _try_log(db: Db, sr: SourceResult, now: datetime):
    try:
        _log_fetch(db, sr, now)
    except DbError:
        pass


def import_model(cfg, db: Db, items: list) -> tuple:
    """Store Jason's model forecasts. Returns (rows_stored, rows_rejected)."""
    rows, bad = fs.model_rows(items, cfg.home_name)
    db.open()
    try:
        schema.ensure(db, "forecast")
        return _store(db, rows), bad
    finally:
        db.close()
