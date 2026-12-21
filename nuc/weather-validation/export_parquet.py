"""Nightly export: weather_reference, forecast_log and the garden weather table -> monthly Parquet files.

Layout (hive style, readable by pyarrow.dataset / pandas / DuckDB with partitioning="hive"):
  <root>/<dataset>/source=<source>/station=<station>/year=YYYY/month=MM/part.parquet
  datasets: reference_hourly, reference_daily, garden_weather (station = weather.location), forecasts (station = location)
  <root>/_manifest.json   what was written and the signature it had; unchanged months are skipped
  <root>/csv/<station>__<source>.csv   optional (--csv): simple daily layout date,temp_max_c,temp_min_c,...
Every database is opened READ ONLY (SET SESSION TRANSACTION READ ONLY); the garden login should be read only too.
Incremental: only months whose row count / newest update changed are rewritten (`--full` rewrites all);
files are written to a temp name and renamed, so a half-written file is never seen.
"""
from __future__ import annotations

import csv
import json
import os
import re
from datetime import date, datetime, timedelta

import pyarrow as pa
import pyarrow.parquet as pq

from common import Db, UTC

SAFE = re.compile(r"[^A-Za-z0-9_.-]")
FORECAST_COLS = [("model", "string"), ("variable", "string"), ("issue_time", "timestamp"), ("valid_time", "timestamp"),
                 ("kind", "string"), ("value", "float64"), ("unit", "string"), ("lead_hours", "int64"),
                 ("observed_value", "float64"), ("observed_source", "string"), ("matched_at", "timestamp")]
CSV_COLS = [("temp_max_c", "temp_max_c"), ("temp_min_c", "temp_min_c"), ("temp_avg_c", "temp_avg_c"),
            ("precipitation_mm", "precip_mm"), ("snowfall_mm", "snowfall_mm"), ("snow_depth_mm", "snow_depth_mm"),
            ("wind_avg_ms", "wind_avg_ms"), ("wind_gust_ms", "wind_gust_ms"), ("wind_peak_ms", "wind_peak_ms"),
            ("wind_dir_deg", "wind_dir_deg")]
README = """weather-export: monthly Parquet files, hive partitioned.
  <dataset>/source=<source>/station=<station>/year=YYYY/month=MM/part.parquet
reference_*  : weather_reference (SI units, obs_time is UTC)
forecasts    : forecast_log forecasts with their observed outcome (UTC); station = forecast location
garden_weather: the garden weather table AS STORED (degF, mph, inches, hPa; obs_time is LOCAL time, location = station)
Read with pyarrow.dataset.dataset(root/<dataset>, partitioning="hive") or DuckDB read_parquet('.../**/*.parquet', hive_partitioning=true).
csv/<station>__<source>.csv : daily values, SI units, header names the columns.
"""


def _arrow_type(db_type: str) -> str:
    t = db_type.lower()
    if t.startswith(("float", "double", "decimal")):
        return "float64"
    if t.startswith(("tinyint", "smallint", "mediumint", "int", "bigint")):
        return "int64"
    if t.startswith(("datetime", "timestamp")):
        return "timestamp"
    if t.startswith("date"):
        return "date"
    return "string"


def _pa_type(name: str):
    return {"float64": pa.float64(), "int64": pa.int64(), "timestamp": pa.timestamp("s"),
            "date": pa.date32(), "string": pa.string()}[name]


def table_columns(db: Db, table: str, skip=()) -> list:
    return [(r[0], _arrow_type(r[1])) for r in db.query(f"SHOW COLUMNS FROM `{table}`") if r[0] not in skip]


def dataset_specs(cfg, dbs: dict) -> dict:
    """name -> dict(db, groups_sql, rows_sql, columns[(name, type)], station, source)."""
    specs = {}
    if "ref" in dbs:
        for name, table, tcol in (("reference_hourly", "obs_hourly", "obs_time"), ("reference_daily", "obs_daily", "obs_date")):
            cols = table_columns(dbs["ref"], table, skip=("station_id", "source", "updated_at"))
            specs[name] = {
                "db": "ref", "columns": [("station_id", "string"), ("source", "string")] + cols,
                "groups": f"SELECT source, station_id, YEAR({tcol}), MONTH({tcol}), COUNT(*), CAST(MAX(updated_at) AS CHAR) "
                          f"FROM {table} GROUP BY 1,2,3,4",
                "rows": f"SELECT {', '.join(['station_id', 'source'] + [c for c, _ in cols])} FROM {table} "
                        f"WHERE source=%s AND station_id=%s AND YEAR({tcol})=%s AND MONTH({tcol})=%s ORDER BY {tcol}",
            }
    if "fc" in dbs:
        cols = ", ".join(f"f.{c}" if i < 8 else f"o.{c}" for i, (c, _) in enumerate(FORECAST_COLS))
        specs["forecasts"] = {
            "db": "fc", "columns": [("source", "string"), ("location", "string")] + FORECAST_COLS,
            "groups": "SELECT f.source, f.location, YEAR(f.valid_time), MONTH(f.valid_time), COUNT(*), "
                      "CONCAT(CAST(MAX(f.updated_at) AS CHAR), '|', IFNULL(CAST(MAX(o.updated_at) AS CHAR), '')) "
                      "FROM forecast f LEFT JOIN outcome o ON o.forecast_id=f.id GROUP BY 1,2,3,4",
            "rows": f"SELECT f.source, f.location, {cols} FROM forecast f LEFT JOIN outcome o ON o.forecast_id=f.id "
                    "WHERE f.source=%s AND f.location=%s AND YEAR(f.valid_time)=%s AND MONTH(f.valid_time)=%s "
                    "ORDER BY f.valid_time, f.model, f.variable, f.issue_time",
        }
    if "garden" in dbs:
        cols = table_columns(dbs["garden"], "weather", skip=("id", "location", "source"))
        specs["garden_weather"] = {
            "db": "garden", "columns": [("location", "string"), ("source", "string")] + cols, "recent_months": 2,
            "groups": "SELECT source, location, YEAR(obs_time), MONTH(obs_time), COUNT(*), CAST(MAX(id) AS CHAR) "
                      "FROM weather GROUP BY 1,2,3,4",
            "rows": f"SELECT location, source, {', '.join(c for c, _ in cols)} FROM weather "
                    "WHERE source=%s AND location=%s AND YEAR(obs_time)=%s AND MONTH(obs_time)=%s ORDER BY obs_time",
        }
    return specs


def _clean(v):
    if isinstance(v, datetime):
        return v.replace(microsecond=0)
    return v


def write_parquet(path: str, columns: list, rows: list) -> None:
    schema = pa.schema([(n, _pa_type(t)) for n, t in columns])
    data = {n: [_clean(r[i]) for r in rows] for i, (n, _) in enumerate(columns)}
    table = pa.Table.from_pydict(data, schema=schema)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    pq.write_table(table, tmp, compression="zstd")
    os.replace(tmp, path)


def part_dir(root: str, dataset: str, source, station, year: int, month: int) -> str:
    return os.path.join(root, dataset, f"source={SAFE.sub('_', str(source))}", f"station={SAFE.sub('_', str(station))}",
                        f"year={year}", f"month={month:02d}")


def load_manifest(root: str) -> dict:
    try:
        with open(os.path.join(root, "_manifest.json"), encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return {}


def save_manifest(root: str, m: dict) -> None:
    os.makedirs(root, exist_ok=True)
    tmp = os.path.join(root, "_manifest.json.tmp")
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(m, fh, indent=1, sort_keys=True)
    os.replace(tmp, os.path.join(root, "_manifest.json"))


def export_dataset(name: str, spec: dict, db: Db, root: str, manifest: dict, now: datetime, full: bool) -> dict:
    done = skipped = rows_total = 0
    entries = manifest.setdefault(name, {})
    recent_from = None
    if spec.get("recent_months"):
        d = now.date().replace(day=1)
        for _ in range(spec["recent_months"] - 1):
            d = (d - timedelta(days=1)).replace(day=1)
        recent_from = (d.year, d.month)
    for source, station, year, month, count, sig in db.query(spec["groups"]):
        if year is None or month is None:
            continue
        key = f"source={source}/station={station}/year={year}/month={month:02d}"
        path = os.path.join(part_dir(root, name, source, station, year, month), "part.parquet")
        signature = f"{count}|{sig}"
        recent = recent_from is not None and (year, month) >= recent_from
        if not full and not recent and entries.get(key, {}).get("sig") == signature and os.path.exists(path):
            skipped += 1
            continue
        rows = db.query(spec["rows"], (source, station, year, month))
        write_parquet(path, spec["columns"], rows)
        entries[key] = {"rows": len(rows), "sig": signature, "written_at": now.strftime("%Y-%m-%dT%H:%M:%SZ")}
        done += 1
        rows_total += len(rows)
    return {"written": done, "skipped": skipped, "rows": rows_total}


# ---- optional CSV copies ----------------------------------------------------------------------------

def write_csvs(cfg, ref: Db, root: str) -> int:
    n = 0
    cols = ", ".join(c for _, c in CSV_COLS)
    for station, source in ref.query("SELECT DISTINCT station_id, source FROM obs_daily ORDER BY 1, 2"):
        rows = ref.query(f"SELECT obs_date, {cols} FROM obs_daily WHERE station_id=%s AND source=%s ORDER BY obs_date",
                         (station, source))
        path = os.path.join(root, "csv", f"{SAFE.sub('_', station)}__{SAFE.sub('_', source)}.csv")
        os.makedirs(os.path.dirname(path), exist_ok=True)
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8", newline="") as fh:
            w = csv.writer(fh)
            w.writerow(["date"] + [h for h, _ in CSV_COLS])
            for r in rows:
                w.writerow([r[0].isoformat()] + ["" if v is None else v for v in r[1:]])
        os.replace(tmp, path)
        n += 1
    return n


def run_export(cfg, *, full: bool = False, csv_copies: bool = False, now: datetime | None = None,
               root: str | None = None, only: list | None = None) -> dict:
    now = now or datetime.now(UTC)
    root = root or cfg.export_root
    dbs: dict = {}
    for key, conf in (("ref", cfg.ref_db), ("fc", cfg.fc_db), ("garden", cfg.garden_db)):
        if conf is not None and (not only or any(o.startswith({"ref": "reference", "fc": "forecast", "garden": "garden"}[key])
                                                  for o in only)):
            dbs[key] = Db(conf, read_only=True)
    if not dbs:
        raise ValueError("no database configured for the export")
    for d in dbs.values():
        d.open()
    try:
        manifest = load_manifest(root)
        summary = {"datasets": {}, "skipped_datasets": []}
        for name, spec in dataset_specs(cfg, dbs).items():
            if only and name not in only:
                continue
            summary["datasets"][name] = export_dataset(name, spec, dbs[spec["db"]], root, manifest, now, full)
            save_manifest(root, manifest)                      # progress survives a crash
        if csv_copies and "ref" in dbs:
            summary["csv_files"] = write_csvs(cfg, dbs["ref"], root)
        for name in ("reference_hourly", "reference_daily", "forecasts", "garden_weather"):
            if name not in summary["datasets"]:
                summary["skipped_datasets"].append(name)
        readme = os.path.join(root, "README.txt")
        if not os.path.exists(readme):
            with open(readme, "w", encoding="utf-8") as fh:
                fh.write(README)
    finally:
        for d in dbs.values():
            d.close()
    return summary
