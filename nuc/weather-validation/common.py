"""Shared pieces: config, database access, small helpers.

Config layers (later wins): config.toml (no secrets) < secrets file (KEY=VALUE, mounted read-only) < environment.
Database settings are per database and prefixed:
  REF_DB_*     weather_reference   (HOST USER PASSWORD NAME PORT)
  FC_DB_*      forecast_log
  GARDEN_DB_*  the garden `weather` table, opened READ ONLY, only needed by the export
Nothing here prints or repr()s a password.
"""
from __future__ import annotations

import math
import os
import re
import tomllib
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Mapping

import pymysql
import pymysql.err

UTC = timezone.utc
DEFAULT_CONFIG = "/app/config.toml"


class ConfigError(Exception):
    """Bad or missing configuration. Messages never contain secret values."""


class DbError(Exception):
    """Database failure reduced to a safe code (db_<mysql errno>); the driver text can hold the host name."""

    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


# ---- config ----------------------------------------------------------------------

@dataclass(frozen=True)
class DbConfig:
    host: str
    user: str
    password: str = field(repr=False)
    name: str = ""
    port: int = 3306


def load_secrets(path) -> dict:
    if not path:
        return {}
    p = Path(path)
    if not p.is_file():
        raise ConfigError(f"secrets file not found: {p}")
    out = {}
    for line in p.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        v = v.strip()
        if len(v) >= 2 and v[0] == v[-1] and v[0] in "\"'":
            v = v[1:-1]
        out[k.strip()] = v
    return out


def _db(prefix: str, env: Mapping, sec: Mapping, default_name: str) -> DbConfig | None:
    def pick(key):
        return env.get(f"{prefix}_DB_{key}") or sec.get(f"{prefix}_DB_{key}")
    host, user, pw = pick("HOST"), pick("USER"), pick("PASSWORD")
    if not (host and user and pw):
        return None
    try:
        port = int(pick("PORT") or 3306)
    except ValueError:
        raise ConfigError(f"{prefix}_DB_PORT is not a number") from None
    return DbConfig(host, user, pw, pick("NAME") or default_name, port)


@dataclass(frozen=True)
class Config:
    raw: dict
    home_name: str
    home_lat: float
    home_lon: float
    timezone: str
    stations: tuple          # of dicts (validated)
    contact: str | None
    ref_db: DbConfig | None
    fc_db: DbConfig | None
    garden_db: DbConfig | None
    export_root: str
    status_file: str

    def sect(self, name: str) -> dict:
        return self.raw.get(name, {})

    def user_agent(self) -> str:
        if not self.contact:
            raise ConfigError("WEATHER_CONTACT is not set (NWS asks for a contact in the User-Agent)")
        return f"(garden-for-all-weather-validation, {self.contact})"

    def need(self, which: str) -> DbConfig:
        db = {"ref": self.ref_db, "fc": self.fc_db, "garden": self.garden_db}[which]
        if db is None:
            raise ConfigError(f"database settings for '{which}' are not set (secrets file or env)")
        return db


STATION_ID = re.compile(r"^[A-Za-z0-9_]{2,16}$")
SAFE_ID = re.compile(r"^[A-Z0-9]{2,16}$")
INT_KEYS = {
    "reference": ["daily_years", "hourly_years", "chunk_days_hourly", "max_chunks_per_run", "interval_hours",
                  "catchup_minutes", "daily_days", "hourly_days"],
    "forecast": ["interval_hours", "horizon_hours"],
    "score": ["lag_hours", "match_window_days", "scoreboard_days"],
}


def load_config(path=None, env: Mapping | None = None) -> Config:
    env = os.environ if env is None else env
    path = path or env.get("CONFIG_FILE") or DEFAULT_CONFIG
    try:
        with open(path, "rb") as fh:
            raw = tomllib.load(fh)
    except (OSError, tomllib.TOMLDecodeError) as e:
        raise ConfigError(f"cannot read config file {path}: {type(e).__name__}") from None
    home = raw.get("home", {})
    name = str(home.get("name", ""))
    if not re.fullmatch(r"[a-z0-9_]{1,32}", name):
        raise ConfigError("home.name must be 1-32 chars of a-z 0-9 _")
    try:
        lat, lon = float(home["lat"]), float(home["lon"])
    except (KeyError, TypeError, ValueError):
        raise ConfigError("home.lat / home.lon must be numbers") from None
    if not (-90 <= lat <= 90 and -180 <= lon <= 180):
        raise ConfigError("home.lat / home.lon out of range")
    tz = str(home.get("timezone", ""))
    if not re.fullmatch(r"[A-Za-z_]+(/[A-Za-z_+\-0-9]+)*", tz):
        raise ConfigError("home.timezone looks wrong (example America/New_York)")

    # env overrides for the bounded history, handy for tests: REF_DAILY_DAYS / REF_HOURLY_DAYS
    ref = raw.setdefault("reference", {})
    for k in ("daily_days", "hourly_days"):
        if env.get(f"REF_{k.upper()}"):
            ref[k] = int(env[f"REF_{k.upper()}"])
    for sect, keys in INT_KEYS.items():
        for k in keys:
            v = raw.get(sect, {}).get(k)
            if v is not None and (isinstance(v, bool) or not isinstance(v, int) or v < 0):
                raise ConfigError(f"[{sect}] {k} must be a whole number >= 0")
    if ref.get("max_chunks_per_run", 3) < 1 or ref.get("interval_hours", 6) < 1:
        raise ConfigError("[reference] max_chunks_per_run and interval_hours must be at least 1")
    if raw.get("forecast", {}).get("interval_hours", 6) < 1:
        raise ConfigError("[forecast] interval_hours must be at least 1")
    if raw.get("fetch", {}).get("delay_seconds", 2.0) < 1:
        raise ConfigError("[fetch] delay_seconds must be at least 1 (be polite)")

    stations, seen = [], set()
    for s in raw.get("station", []):
        sid = str(s.get("id", ""))
        if not STATION_ID.match(sid) or sid in seen:
            raise ConfigError(f"bad or duplicate station id {sid!r}")
        seen.add(sid)
        for key in ("ghcnd", "iem"):
            if s.get(key) is not None and not SAFE_ID.match(str(s[key])):
                raise ConfigError(f"station {sid}: bad {key} id")
        try:
            float(s["lat"]); float(s["lon"])
        except (KeyError, TypeError, ValueError):
            raise ConfigError(f"station {sid}: lat/lon must be numbers") from None
        if not (s.get("ghcnd") or s.get("iem") or s.get("openmeteo")):
            raise ConfigError(f"station {sid}: needs at least one of ghcnd, iem, openmeteo")
        stations.append(dict(s))
    if not stations:
        raise ConfigError("no [[station]] entries")
    truth = raw.get("score", {}).get("truth_station")
    if truth and truth not in seen:
        raise ConfigError("score.truth_station is not a configured station")

    sec = load_secrets(env.get("WEATHER_SECRETS_FILE")) if env.get("WEATHER_SECRETS_FILE") else {}
    return Config(
        raw=raw, home_name=name, home_lat=lat, home_lon=lon, timezone=tz, stations=tuple(stations),
        contact=env.get("WEATHER_CONTACT") or sec.get("WEATHER_CONTACT") or None,
        ref_db=_db("REF", env, sec, "weather_reference"),
        fc_db=_db("FC", env, sec, "forecast_log"),
        garden_db=_db("GARDEN", env, sec, "juns_garden_db"),
        export_root=env.get("EXPORT_ROOT") or raw.get("export", {}).get("root", "/export"),
        status_file=env.get("STATUS_FILE") or "/tmp/weather-validation.status",
    )


# ---- database ----------------------------------------------------------------------

def _guard(fn):
    def wrapper(*a, **kw):
        try:
            return fn(*a, **kw)
        except pymysql.err.MySQLError as e:
            code = e.args[0] if e.args and isinstance(e.args[0], int) else 0
            raise DbError(f"db_{code}") from None
        except OSError:
            raise DbError("db_network") from None
    return wrapper


class Db:
    """Thin pymysql wrapper. `columns` per table is the whitelist: unknown keys are ignored, None is never written."""

    def __init__(self, cfg: DbConfig, *, read_only: bool = False, connect=pymysql.connect):
        self.cfg, self.read_only, self._connect = cfg, read_only, connect
        self.conn = None

    @_guard
    def open(self):
        c = self.cfg
        self.conn = self._connect(host=c.host, port=c.port, user=c.user, password=c.password, database=c.name,
                                  charset="utf8mb4", connect_timeout=10, read_timeout=120, write_timeout=60,
                                  autocommit=False)
        if self.read_only:
            with self.conn.cursor() as cur:
                cur.execute("SET SESSION TRANSACTION READ ONLY")

    def close(self):
        if self.conn is not None:
            try:
                self.conn.close()
            finally:
                self.conn = None

    def __enter__(self):
        self.open()
        return self

    def __exit__(self, *exc):
        self.close()

    @_guard
    def run_script(self, sql: str):
        """Run ';'-separated statements (schema files). Comments starting with -- are stripped."""
        with self.conn.cursor() as cur:
            for stmt in re.sub(r"--[^\n]*", "", sql).split(";"):
                if stmt.strip():
                    cur.execute(stmt)
        self.conn.commit()

    @_guard
    def query(self, sql: str, args=None) -> list:
        with self.conn.cursor() as cur:
            cur.execute(sql, args)
            rows = cur.fetchall()
        self.conn.rollback() if not self.read_only else self.conn.commit()
        return list(rows)

    @_guard
    def stream(self, sql: str, args=None, batch: int = 5000):
        """Yield rows without loading them all (server-side cursor)."""
        cur = self.conn.cursor(pymysql.cursors.SSCursor)
        try:
            cur.execute(sql, args)
            while True:
                rows = cur.fetchmany(batch)
                if not rows:
                    break
                yield from rows
        finally:
            cur.close()
            self.conn.commit()

    @_guard
    def execute(self, sql: str, args=None):
        with self.conn.cursor() as cur:
            cur.execute(sql, args)
        self.conn.commit()

    @_guard
    def upsert(self, table: str, rows: list, key_cols: tuple, columns: set) -> int:
        """INSERT ... ON DUPLICATE KEY UPDATE. Rows are grouped by which value columns they have; None is skipped
        so a later, emptier row never blanks a stored value. Returns rows submitted."""
        groups: dict = {}
        for r in rows:
            vals = tuple(sorted(k for k, v in r.items() if k in columns and k not in key_cols and v is not None))
            if vals and all(r.get(k) is not None for k in key_cols):
                groups.setdefault(vals, []).append(r)
        n = 0
        try:
            with self.conn.cursor() as cur:
                for vals, grp in groups.items():
                    cols = (*key_cols, *vals)
                    names = ",".join(f"`{c}`" for c in cols)
                    marks = ",".join(["%s"] * len(cols))
                    upd = ",".join(f"`{c}`=VALUES(`{c}`)" for c in vals)
                    cur.executemany(f"INSERT INTO `{table}` ({names}) VALUES ({marks}) ON DUPLICATE KEY UPDATE {upd}",
                                    [[r[c] for c in cols] for r in grp])
                    n += len(grp)
            self.conn.commit()
        except Exception:
            self.conn.rollback()
            raise
        return n


# ---- small helpers ----------------------------------------------------------------------

def haversine_km(lat1, lon1, lat2, lon2) -> float:
    p1, p2 = math.radians(lat1), math.radians(lat2)
    a = math.sin((p2 - p1) / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(math.radians(lon2 - lon1) / 2) ** 2
    return 2 * 6371.0088 * math.asin(math.sqrt(a))


def f_to_c(f):
    return None if f is None else (f - 32) * 5 / 9


def num(v):
    """float or None for '', None, 'M', 'T'-style junk."""
    if v is None:
        return None
    try:
        x = float(str(v).strip())
    except ValueError:
        return None
    return None if math.isnan(x) else x


def utc_now() -> datetime:
    return datetime.now(UTC)


def naive_utc(dt: datetime) -> datetime:
    return dt.astimezone(UTC).replace(tzinfo=None)


def hour_floor(dt: datetime) -> datetime:
    return dt.replace(minute=0, second=0, microsecond=0)


def station_pressure(slp_hpa: float, elev_m: float, temp_c: float | None) -> float:
    """Sea-level pressure -> approximate station pressure (what a garden 'surface_pressure' is)."""
    tk = (temp_c if temp_c is not None else 15.0) + 273.15 + 0.0065 * elev_m / 2
    return slp_hpa * math.exp(-9.80665 * elev_m / (287.05 * tk))


CLOUD_PCT = {"CLR": 0, "SKC": 0, "NCD": 0, "NSC": 0, "FEW": 18, "SCT": 44, "BKN": 75, "OVC": 100, "VV": 100}


def write_status(path: str, ok: bool, now: datetime):
    """Tiny status file for healthchecks: last run time and last PASS time."""
    import json
    try:
        last = now.timestamp() if ok else json.load(open(path)).get("last_pass_ts", 0)
    except (OSError, ValueError):
        last = now.timestamp() if ok else 0
    try:
        with open(path, "w", encoding="utf-8") as fh:
            json.dump({"ts": now.timestamp(), "ok": ok, "last_pass_ts": last}, fh)
    except OSError:
        pass


def healthy(path: str, max_age_s: float, now: float | None = None) -> bool:
    import json, time
    try:
        last = json.load(open(path)).get("last_pass_ts", 0)
    except (OSError, ValueError):
        return False
    return (now or time.time()) - last < max_age_s
