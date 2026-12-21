"""Load weather_reference: bounded, incremental, resumable, idempotent.

Each (job, station) remembers `loaded_through` in load_state. A run re-reads a few days before it (late and
revised data), then walks forward in chunks, at most max_chunks_per_run chunks per job and station, saving
progress after every chunk. So a first run over 5 years of daily and 2 years of hourly data takes a few runs,
never one big burst, and a crash resumes where it stopped.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, timedelta

import ref_sources as src
import schema
from common import Db, DbError, UTC, haversine_km, naive_utc
from http_client import HttpError

DEFAULTS = {"daily_years": 5, "hourly_years": 2, "chunk_days_hourly": 60, "chunk_days_daily": 365,
            "max_chunks_per_run": 3, "interval_hours": 6, "catchup_minutes": 10,
            "overlap_days_ghcnd": 7, "overlap_days_iem": 2, "overlap_days_openmeteo": 3,
            "openmeteo_lag_days": 3, "chunk_days_openmeteo_hourly": 180, "chunk_days_openmeteo_daily": 1830}


@dataclass(frozen=True)
class JobSpec:
    name: str
    chunk_days: int
    overlap_days: int
    lag_days: int
    back_days: int


def settings(cfg) -> dict:
    s = dict(DEFAULTS)
    s.update(cfg.sect("reference"))
    return s


def job_specs(cfg) -> dict:
    s = settings(cfg)
    daily = s.get("daily_days") or int(s["daily_years"] * 365)
    hourly = s.get("hourly_days") or int(s["hourly_years"] * 365)
    return {
        "ghcnd_daily": JobSpec("ghcnd_daily", s["chunk_days_daily"], s["overlap_days_ghcnd"], 0, daily),
        "iem_asos_hourly": JobSpec("iem_asos_hourly", s["chunk_days_hourly"], s["overlap_days_iem"], 0, hourly),
        "openmeteo_hourly": JobSpec("openmeteo_hourly", s["chunk_days_openmeteo_hourly"], s["overlap_days_openmeteo"],
                                    s["openmeteo_lag_days"], hourly),
        "openmeteo_daily": JobSpec("openmeteo_daily", s["chunk_days_openmeteo_daily"], s["overlap_days_openmeteo"],
                                   s["openmeteo_lag_days"], daily),
    }


def plan_first_chunk(loaded_through: date | None, today: date, spec: JobSpec):
    """(start, end) of the first chunk of this run, or None when the window is empty."""
    target_end = today - timedelta(days=spec.lag_days)
    horizon_start = target_end - timedelta(days=spec.back_days - 1)
    if loaded_through is None:
        start = horizon_start
    else:
        start = max(loaded_through - timedelta(days=spec.overlap_days), horizon_start)
    start = min(start, target_end)
    return start, min(start + timedelta(days=spec.chunk_days - 1), target_end), target_end


@dataclass
class JobResult:
    job: str
    station: str
    rows: int = 0
    chunks: int = 0
    error: str | None = None
    behind: bool = False


@dataclass
class RefResult:
    jobs: list = field(default_factory=list)
    error: str | None = None
    secs: float = 0.0
    when: datetime = field(default_factory=lambda: datetime.now(UTC))

    @property
    def ok(self) -> bool:
        return not (self.error or any(j.error for j in self.jobs))

    @property
    def behind(self) -> int:
        return sum(j.behind for j in self.jobs)

    def line(self) -> str:
        p = [self.when.strftime("%Y-%m-%dT%H:%M:%SZ"), "PASS" if self.ok else "FAIL",
             f"rows={sum(j.rows for j in self.jobs)}", f"jobs={len(self.jobs)}", f"behind={self.behind}"]
        if self.error:
            p.append(f"error={self.error}")
        errs = [f"{j.job}:{j.station}=ERR:{j.error}" for j in self.jobs if j.error]
        p.append("errors=" + (",".join(errs) if errs else "-"))
        p.append(f"secs={self.secs:.1f}")
        return " ".join(p)


def _safe(e: Exception) -> str:
    if isinstance(e, HttpError):
        return e.kind
    if isinstance(e, DbError):
        return e.code
    return "unexpected_" + type(e).__name__


def sync_stations(cfg, db: Db) -> None:
    rows = []
    for s in cfg.stations:
        rows.append({"station_id": s["id"], "name": s.get("name"), "lat": float(s["lat"]), "lon": float(s["lon"]),
                     "elevation_m": s.get("elevation_m"), "ghcnd_id": s.get("ghcnd"), "iem_id": s.get("iem"),
                     "distance_km": round(haversine_km(cfg.home_lat, cfg.home_lon, float(s["lat"]), float(s["lon"])), 1),
                     "role": s.get("role")})
    db.upsert("station", rows, ("station_id",), set(schema.STATION_COLS))


def _state(db: Db, job: str, sid: str):
    r = db.query("SELECT loaded_through FROM load_state WHERE job=%s AND station_id=%s", (job, sid))
    return r[0][0] if r else None


def _save(db: Db, job: str, sid: str, through: date, rows: int, now: datetime, status: str):
    db.execute("INSERT INTO load_state (job, station_id, loaded_through, rows_total, last_run, last_status) "
               "VALUES (%s,%s,%s,%s,%s,%s) ON DUPLICATE KEY UPDATE loaded_through=VALUES(loaded_through), "
               "rows_total=rows_total+VALUES(rows_total), last_run=VALUES(last_run), last_status=VALUES(last_status)",
               (job, sid, through, rows, naive_utc(now), status))


def _fetch_rows(job: str, st: dict, client, start: date, end: date) -> tuple:
    """(table, rows) for one chunk."""
    sid = st["id"]
    if job == "ghcnd_daily":
        return "obs_daily", src.ghcnd_rows(src.fetch_ghcnd(client, st["ghcnd"], start, end), sid)
    if job == "iem_asos_hourly":
        text = src.fetch_iem(client, st["iem"], start, end)
        return "obs_hourly", src.iem_rows(text, sid, float(st.get("elevation_m") or 0))
    data = src.fetch_om(client, float(st["lat"]), float(st["lon"]), start, end, hourly=(job == "openmeteo_hourly"))
    if job == "openmeteo_hourly":
        return "obs_hourly", src.om_hourly_rows(data, sid)
    return "obs_daily", src.om_daily_rows(data, sid)


def jobs_for(cfg) -> list:
    out = []
    for st in cfg.stations:
        if st.get("ghcnd"):
            out.append(("ghcnd_daily", st))
        if st.get("iem"):
            out.append(("iem_asos_hourly", st))
        if st.get("openmeteo"):
            out += [("openmeteo_hourly", st), ("openmeteo_daily", st)]
    return out


def run_reference(cfg, db, client, *, now: datetime | None = None, only_station: str | None = None,
                  only_job: str | None = None, max_chunks: int | None = None) -> RefResult:
    import time
    t0 = time.monotonic()
    now = now or datetime.now(UTC)
    today = now.date()
    res = RefResult(when=now)
    specs = job_specs(cfg)
    limit = max_chunks or settings(cfg)["max_chunks_per_run"]
    try:
        db.open()
        schema.ensure(db, "reference")
        sync_stations(cfg, db)
    except DbError as e:
        res.error = e.code
        res.secs = time.monotonic() - t0
        return res
    try:
        for job, st in jobs_for(cfg):
            if (only_station and st["id"] != only_station) or (only_job and job != only_job):
                continue
            spec = specs[job]
            jr = JobResult(job, st["id"])
            res.jobs.append(jr)
            try:
                through = _state(db, job, st["id"])
                start, end, target = plan_first_chunk(through, today, spec)
                while jr.chunks < limit:
                    table, rows = _fetch_rows(job, st, client, start, end)
                    key = schema.HOURLY_KEY if table == "obs_hourly" else schema.DAILY_KEY
                    cols = set(schema.OBS_HOURLY_COLS if table == "obs_hourly" else schema.OBS_DAILY_COLS)
                    n = db.upsert(table, rows, key, cols)
                    _save(db, job, st["id"], end, n, now, "ok")      # progress is saved after every chunk
                    jr.rows += n
                    jr.chunks += 1
                    if end >= target:
                        break
                    start = end + timedelta(days=1)
                    end = min(start + timedelta(days=spec.chunk_days - 1), target)
                jr.behind = end < target
            except (HttpError, DbError) as e:
                jr.error = _safe(e)
            except Exception as e:                               # one broken job never stops the others
                jr.error = _safe(e)
    finally:
        db.close()
    res.secs = time.monotonic() - t0
    return res
