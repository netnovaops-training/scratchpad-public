"""Against REAL throwaway MariaDB databases (reference, forecast, garden weather table with the real schema).
Skipped unless the test script provides WEATHER_SECRETS_FILE (+ WV_TEST_ADMIN_SECRETS to seed and clean)."""
import json
import os
import time
from datetime import date, datetime, timedelta, timezone

import pyarrow.dataset as ds
import pyarrow.parquet as pq
import pytest

import export_parquet as ex
import forecast_logger as fl
import forecast_sources as fs
import reference_loader as rl
import schema
import score_forecasts as sf
from common import Db, DbError, DbConfig
from conftest import FakeClient, fx_json, fx_text, make_cfg, needs_db, small_stations, sql
from test_forecast import routes as fc_routes
from test_loader import routes as ref_routes

pytestmark = needs_db
UTC = timezone.utc
NOW = datetime(2026, 10, 27, 12, 0, tzinfo=UTC)


def cols(db, table):
    return [r[0] for r in db.query(f"SHOW COLUMNS FROM `{table}`")]


def test_code_and_real_tables_agree_on_columns(clean_dbs):
    with Db(clean_dbs.need("ref")) as r, Db(clean_dbs.need("fc")) as f:
        assert cols(r, "obs_hourly") == ["station_id", "source", "obs_time"] + schema.OBS_HOURLY_COLS + ["updated_at"]
        assert cols(r, "obs_daily") == ["station_id", "source", "obs_date"] + schema.OBS_DAILY_COLS + ["updated_at"]
        assert cols(r, "station") == ["station_id"] + schema.STATION_COLS + ["updated_at"]
        assert cols(f, "forecast")[:7] == ["id", "source", "model", "location", "variable", "issue_time", "valid_time"]
        assert set(schema.FORECAST_COLS) <= set(cols(f, "forecast"))


def test_schema_can_be_applied_again_without_harm(clean_dbs):
    with Db(clean_dbs.need("ref")) as r:
        r.upsert("station", [{"station_id": "A", "name": "keep me"}], ("station_id",), set(schema.STATION_COLS))
        schema.ensure(r, "reference")
        schema.ensure(r, "reference")
        assert r.query("SELECT name FROM station")[0][0] == "keep me"


def test_upsert_is_idempotent_never_blanks_and_ignores_unknown_columns(clean_dbs):
    row = {"station_id": "KALB", "source": "iem_asos", "obs_time": datetime(2026, 10, 1, 5), "temperature_c": 5.0,
           "humidity_pct": 60.0, "evil; DROP": 1}
    with Db(clean_dbs.need("ref")) as r:
        for _ in range(2):
            assert r.upsert("obs_hourly", [row], schema.HOURLY_KEY, set(schema.OBS_HOURLY_COLS)) == 1
        r.upsert("obs_hourly", [{**row, "temperature_c": 6.5, "humidity_pct": None}], schema.HOURLY_KEY,
                 set(schema.OBS_HOURLY_COLS))
        assert r.query("SELECT COUNT(*), MAX(temperature_c), MAX(humidity_pct) FROM obs_hourly") == [(1, 6.5, 60.0)]


def test_wrong_password_gives_a_code_not_the_host(clean_dbs):
    good = clean_dbs.need("ref")
    with pytest.raises(DbError) as e:
        Db(DbConfig(good.host, good.user, "wrong", good.name, good.port)).open()
    assert e.value.code.startswith("db_") and good.host not in str(e.value)


def test_reference_load_twice_into_the_real_database(clean_dbs):
    cfg = make_cfg(stations=small_stations(), WEATHER_SECRETS_FILE=os.environ["WEATHER_SECRETS_FILE"],
                   REF_DAILY_DAYS="10", REF_HOURLY_DAYS="3")
    counts = []
    for _ in range(2):
        res = rl.run_reference(cfg, Db(cfg.need("ref")), FakeClient(ref_routes()), now=NOW)
        assert res.ok, res.line()
        with Db(cfg.need("ref")) as d:
            counts.append((d.query("SELECT COUNT(*) FROM obs_hourly")[0][0], d.query("SELECT COUNT(*) FROM obs_daily")[0][0]))
    assert counts[0] == counts[1] == (120, 15)
    with Db(cfg.need("ref")) as d:
        assert d.query("SELECT loaded_through FROM load_state WHERE job='ghcnd_daily' AND station_id='KALB'") == [(date(2026, 10, 27),)]
        assert d.query("SELECT COUNT(*) FROM station") == [(2,)]
        assert d.query("SELECT rows_total FROM load_state WHERE job='iem_asos_hourly'")[0][0] == 96   # two runs x 48 rows


def test_forecast_log_twice_and_foreign_key_cascade(clean_dbs):
    cfg = make_cfg(WEATHER_SECRETS_FILE=os.environ["WEATHER_SECRETS_FILE"])
    for _ in range(2):
        res = fl.run_forecast(cfg, Db(cfg.need("fc")), FakeClient(fc_routes()), now=NOW)
        assert res.ok, res.line()
    with Db(cfg.need("fc")) as d:
        n = d.query("SELECT COUNT(*) FROM forecast")[0][0]
        assert n > 300 and d.query("SELECT COUNT(*) FROM fetch_log")[0][0] == 4
        assert d.query("SELECT COUNT(*) - COUNT(DISTINCT source, model, location, variable, issue_time, valid_time) FROM forecast") == [(0,)]
        fid = d.query("SELECT id FROM forecast LIMIT 1")[0][0]
        d.upsert("outcome", [{"forecast_id": fid, "observed_value": 1.0, "observed_source": "t", "matched_at": datetime(2026, 1, 1)}],
                 ("forecast_id",), {"observed_value", "observed_source", "matched_at"})
        d.execute("DELETE FROM forecast WHERE id=%s", (fid,))
        assert d.query("SELECT COUNT(*) FROM outcome") == [(0,)]


def test_import_model_through_the_real_database(clean_dbs, tmp_path):
    cfg = make_cfg(WEATHER_SECRETS_FILE=os.environ["WEATHER_SECRETS_FILE"])
    items = [{"model": "xgb_v1", "issue_time": "2026-10-27T06:00:00Z", "valid_time": f"2026-10-27T{h:02d}:00:00Z",
              "variable": "precip_prob", "value": 0.1 * h} for h in range(7, 10)]
    f = tmp_path / "m.json"
    f.write_text(json.dumps({"forecasts": items}))
    for _ in range(2):                                                          # importing twice stores 3 rows, not 6
        assert fl.import_model(cfg, Db(cfg.need("fc")), fs.load_model_file(str(f))) == (3, 0)
    with Db(cfg.need("fc")) as d:
        assert d.query("SELECT source, model, kind, lead_hours FROM forecast ORDER BY valid_time")[0] == ("jason_model", "xgb_v1", "probability", 1)
        assert d.query("SELECT COUNT(*) FROM forecast") == [(3,)]


# ---- matching and scoring with numbers worked out by hand ------------------------------------------------------

def seed_scoring(cfg):
    obs = []

    def o(src, h, **v):
        obs.append({"station_id": "KALB", "source": src, "obs_time": h, **v})
    t12 = datetime(2026, 10, 26, 12)
    for i in range(0, 4):
        o("iem_asos", t12 + timedelta(hours=i), temperature_c=11.0, wind_dir_deg=10.0, precip_mm=1.0 if i == 1 else 0.0)
    o("iem_asos", datetime(2026, 10, 27, 2), temperature_c=9.0)
    o("openmeteo_archive", t12 + timedelta(hours=1), snowfall_mm=2.0, precip_mm=2.0)
    f = []

    def fc(src, model, var, valid, value, issue=datetime(2026, 10, 26, 6), kind="value"):
        f.append({"source": src, "model": model, "location": "clifton_park", "variable": var, "issue_time": issue,
                  "valid_time": valid, "kind": kind, "value": value, "unit": "x",
                  "lead_hours": int((valid - issue).total_seconds() // 3600)})
    fc("nws", "gridpoint", "temperature_c", t12, 10.0)
    fc("nws", "gridpoint", "temperature_c", t12 + timedelta(hours=1), 13.0)
    fc("nws", "gridpoint", "temperature_c", datetime(2026, 10, 27, 2), 8.0)          # 22:00 local on the 26th
    fc("nws", "gridpoint", "wind_dir_deg", t12, 350.0)
    fc("nws", "gridpoint", "precip_prob", t12, 0.8, kind="probability")                # wet hour (obs 13:00 = 1 mm)
    fc("nws", "gridpoint", "precip_prob", t12 + timedelta(hours=1), 0.6, kind="probability")   # dry hour
    fc("open-meteo", "best_match", "precip_prob", t12, 0.2, kind="probability")
    fc("open-meteo", "gfs_seamless", "precip_mm", t12, 0.0)                              # derived: calls dry, was wet
    fc("open-meteo", "gfs_seamless", "precip_mm", t12 + timedelta(hours=1), 0.0)         # derived: dry, was dry
    fc("open-meteo", "gfs_seamless", "snowfall_mm", t12, 1.0)                            # calls snow, snow fell (2 mm)
    fc("nws", "gridpoint", "temperature_c", datetime(2026, 10, 27, 8), 5.0)              # hour has passed, no observation yet: waits
    with Db(cfg.need("ref")) as r:
        r.upsert("obs_hourly", obs, schema.HOURLY_KEY, set(schema.OBS_HOURLY_COLS))
    with Db(cfg.need("fc")) as d:
        d.upsert("forecast", f, schema.FORECAST_KEY, {"kind", "value", "unit", "lead_hours"})
    return len(f)


def pick(rows, **kw):
    hits = [r for r in rows if all(r.get(k) == v for k, v in kw.items())]
    assert len(hits) == 1, (kw, hits)
    return hits[0]


def test_match_then_score_hand_computed(clean_dbs, tmp_path):
    cfg = make_cfg(WEATHER_SECRETS_FILE=os.environ["WEATHER_SECRETS_FILE"], EXPORT_ROOT=str(tmp_path))
    total = seed_scoring(cfg)
    out = tmp_path / "board.json"
    r1 = sf.run_score(cfg, Db(cfg.need("fc")), Db(cfg.need("ref")), now=NOW, out_path=str(out))
    assert r1["matched_now"] == total - 1 and r1["waiting"] == 1
    r2 = sf.run_score(cfg, Db(cfg.need("fc")), Db(cfg.need("ref")), now=NOW, out_path=str(out))      # idempotent
    assert r2["matched_now"] == 0 and r2["waiting"] == 1
    with Db(cfg.need("fc")) as d:
        assert d.query("SELECT COUNT(*) FROM outcome") == [(total - 1,)]
        src = d.query("SELECT DISTINCT observed_source FROM outcome ORDER BY 1")
        assert src == [("iem_asos:KALB",), ("openmeteo_archive:KALB",)]
    board = json.loads(out.read_text())
    assert board["truth_station"] == "KALB" and board["timezone"] == "America/New_York" and "definitions" in board
    d = board["daily"]
    t = pick(d, date="2026-10-26", source="nws", variable="temperature_c", lead="0-24h")
    assert t["n"] == 3 and t["mae"] == 1.333 and t["bias"] == 0.0 and t["rmse"] == 1.414
    assert t["mae_display"] == 2.4 and t["display_unit"] == "F"                       # the 22:00 EDT hour counts on the 26th
    assert pick(d, variable="wind_dir_deg")["mae"] == 20.0                               # 350 vs 10 degrees: 20 the short way
    rain = pick(d, source="nws", variable="rain")
    assert (rain["n"], rain["brier"], rain["hit_rate"], rain["base_rate"]) == (2, 0.2, 0.5, 0.5)
    assert (rain["tp"], rain["fp"], rain["fn"], rain["tn"]) == (1, 1, 0, 0) and rain["derived"] is False
    assert rain["pod"] == 1.0 and rain["far"] == 0.5
    best = pick(d, model="best_match", variable="rain")
    assert best["n"] == 1 and best["brier"] == 0.64 and best["fn"] == 1
    gfs = pick(d, model="gfs_seamless", variable="rain")                                  # amount only: derived 0/1
    assert gfs["derived"] is True and gfs["n"] == 2 and gfs["brier"] == 0.5 and (gfs["fn"], gfs["tn"]) == (1, 1)
    snow = pick(d, variable="snow")
    assert snow["n"] == 1 and snow["tp"] == 1 and snow["brier"] == 0.0
    w = board["weekly"]
    wt = pick(w, week="2026-W44", source="nws", variable="temperature_c")
    assert wt["n"] == 3 and wt["week_start"] == "2026-10-26"
    assert sum(r["n"] for r in d if r["variable"] == "temperature_c") == sum(r["n"] for r in w if r["variable"] == "temperature_c")


def test_precipitation_is_compared_with_the_hour_that_follows_its_label(clean_dbs):
    """Forecast for the hour STARTING 12:00 meets the observation labelled 13:00 (METAR 'last hour')."""
    cfg = clean_dbs
    seed_scoring(cfg)
    with Db(cfg.need("ref")) as r, Db(cfg.need("fc")) as f:
        sf.match_outcomes(cfg, f, r, NOW)
        row = f.query("SELECT o.observed_value FROM forecast x JOIN outcome o ON o.forecast_id=x.id "
                      "WHERE x.variable='precip_prob' AND x.source='nws' AND x.valid_time='2026-10-26 12:00:00'")
    assert row == [(1.0,)]


def test_late_observation_is_matched_by_the_next_run(clean_dbs, tmp_path):
    cfg = clean_dbs
    seed_scoring(cfg)
    out = str(tmp_path / "b.json")
    sf.run_score(cfg, Db(cfg.need("fc")), Db(cfg.need("ref")), now=NOW, out_path=out)
    with Db(cfg.need("ref")) as r:
        r.upsert("obs_hourly", [{"station_id": "KALB", "source": "iem_asos", "obs_time": datetime(2026, 10, 27, 8),
                                 "temperature_c": 4.0}], schema.HOURLY_KEY, set(schema.OBS_HOURLY_COLS))
    res = sf.run_score(cfg, Db(cfg.need("fc")), Db(cfg.need("ref")), now=NOW, out_path=out)
    assert res["matched_now"] == 1 and res["waiting"] == 0


# ---- export ----------------------------------------------------------------------------------------------------------

def seed_export(cfg):
    seed_scoring(cfg)
    with Db(cfg.need("ref")) as r:
        r.upsert("obs_daily", [
            {"station_id": "KALB", "source": "ghcnd", "obs_date": date(2026, 9, 30), "temp_max_c": 15.0, "precip_mm": 1.2},
            {"station_id": "KALB", "source": "ghcnd", "obs_date": date(2026, 10, 1), "temp_max_c": 16.0, "temp_min_c": 4.0},
            {"station_id": "US1NYSC0002", "source": "ghcnd", "obs_date": date(2026, 10, 1), "precip_mm": 0.0, "snowfall_mm": 0.0},
        ], schema.DAILY_KEY, set(schema.OBS_DAILY_COLS))
    sf.run_score(cfg, Db(cfg.need("fc")), Db(cfg.need("ref")), now=NOW, out_path="/tmp/seed-board.json")
    sql("GARDEN", "INSERT INTO weather (obs_time, location, source, temperature, humidity) VALUES "
                  "('2026-10-26 08:00:00','clifton_park','nws',50.5,60), ('2026-10-26 09:00:00','clifton_park','nws',52.0,58), "
                  "('2026-01-05 09:00:00','clifton_park','live',20.0,40)")


def dataset(root, name):
    return ds.dataset(os.path.join(root, name), format="parquet", partitioning="hive").to_table()


def test_export_layout_values_and_incremental_behaviour(clean_dbs, tmp_path):
    cfg = clean_dbs
    seed_export(cfg)
    root = str(tmp_path / "weather-export")
    s1 = ex.run_export(cfg, now=NOW, root=root, csv_copies=True)
    assert set(s1["datasets"]) == {"reference_hourly", "reference_daily", "forecasts", "garden_weather"}
    assert s1["skipped_datasets"] == []
    # layout: dataset/source=/station=/year=/month=/part.parquet
    p = os.path.join(root, "reference_hourly", "source=iem_asos", "station=KALB", "year=2026", "month=10", "part.parquet")
    assert os.path.exists(p)
    assert os.path.exists(os.path.join(root, "reference_daily", "source=ghcnd", "station=KALB", "year=2026", "month=09", "part.parquet"))
    assert os.path.exists(os.path.join(root, "forecasts", "source=nws", "station=clifton_park", "year=2026", "month=10", "part.parquet"))
    assert os.path.exists(os.path.join(root, "garden_weather", "source=nws", "station=clifton_park", "year=2026", "month=10", "part.parquet"))
    assert os.path.exists(os.path.join(root, "README.txt")) and os.path.exists(os.path.join(root, "_manifest.json"))
    t = pq.read_table(p).to_pylist()
    assert len(t) == 5 and t[0]["station_id"] == "KALB" and t[0]["temperature_c"] == 11.0
    assert t[0]["obs_time"] == datetime(2026, 10, 26, 12)
    # hive reading across months and stations
    daily = dataset(root, "reference_daily")
    assert daily.num_rows == 3 and set(daily.column("station").to_pylist()) == {"KALB", "US1NYSC0002"}
    garden = dataset(root, "garden_weather").to_pylist()
    assert sorted(r["temperature"] for r in garden) == [20.0, 50.5, 52.0]
    fc = dataset(root, "forecasts")
    assert fc.num_rows == 11 and sum(v is not None for v in fc.column("observed_value").to_pylist()) == 10
    # csv copies
    csv_lines = open(os.path.join(root, "csv", "KALB__ghcnd.csv")).read().splitlines()
    assert csv_lines[0].startswith("date,temp_max_c,temp_min_c") and csv_lines[1].startswith("2026-09-30,15.0,,")
    # second run: nothing changed, so only the recent garden months are rewritten
    s2 = ex.run_export(cfg, now=NOW, root=root)
    assert s2["datasets"]["reference_hourly"]["written"] == 0 and s2["datasets"]["reference_daily"]["written"] == 0
    assert s2["datasets"]["forecasts"]["written"] == 0
    assert s2["datasets"]["garden_weather"] == {"written": 1, "skipped": 1, "rows": 2}      # Oct (recent) again; January untouched
    # change one reference row: only its month is rewritten
    time.sleep(1.2)
    with Db(cfg.need("ref")) as r:
        r.upsert("obs_daily", [{"station_id": "KALB", "source": "ghcnd", "obs_date": date(2026, 9, 30), "temp_max_c": 99.0}],
                 schema.DAILY_KEY, set(schema.OBS_DAILY_COLS))
    s3 = ex.run_export(cfg, now=NOW, root=root)
    assert s3["datasets"]["reference_daily"]["written"] == 1 and s3["datasets"]["reference_daily"]["skipped"] == 2
    assert any(r["temp_max_c"] == 99.0 for r in dataset(root, "reference_daily").to_pylist())
    # --full rewrites everything
    s4 = ex.run_export(cfg, now=NOW, root=root, full=True)
    assert s4["datasets"]["reference_daily"]["written"] == 3 and s4["datasets"]["reference_daily"]["skipped"] == 0
    assert not [f for _, _, fs_ in os.walk(root) for f in fs_ if f.endswith(".tmp")]


def test_export_only_selected_datasets_and_missing_garden_login(clean_dbs, tmp_path):
    import dataclasses
    cfg = dataclasses.replace(clean_dbs, garden_db=None)
    seed_scoring(cfg)
    s = ex.run_export(cfg, now=NOW, root=str(tmp_path))
    assert "garden_weather" in s["skipped_datasets"] and "forecasts" in s["datasets"]
    s = ex.run_export(cfg, now=NOW, root=str(tmp_path / "b"), only=["reference_hourly"])
    assert list(s["datasets"]) == ["reference_hourly"]


def test_export_connections_are_read_only(clean_dbs):
    with Db(clean_dbs.need("ref"), read_only=True) as d:
        with pytest.raises(DbError) as e:
            d.execute("INSERT INTO station (station_id) VALUES ('X')")
        assert e.value.code == "db_1792"
        assert d.query("SELECT COUNT(*) FROM station") == [(0,)]
    with Db(clean_dbs.need("garden"), read_only=True) as g:           # and the garden login itself has SELECT only
        with pytest.raises(DbError):
            g.execute("INSERT INTO weather (obs_time, location, source) VALUES (NOW(), 'x', 'y')")
