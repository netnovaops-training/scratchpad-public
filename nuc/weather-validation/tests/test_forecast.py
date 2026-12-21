from datetime import datetime, timedelta, timezone

import pytest

import forecast_logger as fl
import forecast_sources as fs
from conftest import FakeClient, FakeDb, fx_json, http_err, make_cfg

UTC = timezone.utc
NOW = datetime(2026, 10, 27, 5, 20, tzinfo=UTC)


def by_var(rows):
    out = {}
    for r in rows:
        out.setdefault(r["variable"], []).append(r)
    return out


def test_nws_grid_fixture_becomes_hourly_rows_in_si_units():
    issue, rows = fs.nws_rows(fx_json("nws_grid.json"), "clifton_park", 72)
    assert issue == datetime(2026, 10, 27, 0, 36, 38, tzinfo=UTC)
    v = by_var(rows)
    assert set(v) == {"temperature_c", "dew_point_c", "humidity_pct", "wind_speed_ms", "wind_gust_ms", "wind_dir_deg",
                      "cloud_cover_pct", "precip_prob", "precip_mm", "snowfall_mm"}
    assert all(r["issue_time"] == datetime(2026, 10, 27, 0, 36, 38) and r["source"] == "nws" and r["model"] == "gridpoint"
               for r in rows)
    first = min(v["temperature_c"], key=lambda r: r["valid_time"])
    assert first["valid_time"] == datetime(2026, 10, 27, 0, 0) and first["lead_hours"] == 0   # floor of the issue hour
    pop = v["precip_prob"][0]
    assert pop["kind"] == "probability" and 0 <= pop["value"] <= 1 and pop["unit"] == "fraction"
    assert all(0 <= r["lead_hours"] <= 72 for r in rows)
    assert all(r["valid_time"] < datetime(2026, 10, 30, 0, 36) for r in rows)                  # horizon respected
    keys = [(r["variable"], r["valid_time"]) for r in rows]
    assert len(keys) == len(set(keys))                                                         # one value per hour


def test_nws_wind_is_converted_from_kmh_and_amounts_are_spread_over_their_period():
    grid = {"properties": {
        "updateTime": "2026-10-27T00:36:38+00:00",
        "windSpeed": {"uom": "wmoUnit:km_h-1", "values": [{"validTime": "2026-10-27T01:00:00+00:00/PT2H", "value": 36}]},
        "quantitativePrecipitation": {"uom": "wmoUnit:mm", "values": [{"validTime": "2026-10-27T00:00:00+00:00/PT6H", "value": 6}]},
        "snowfallAmount": {"uom": "wmoUnit:mm", "values": [{"validTime": "2026-10-27T06:00:00+00:00/P1DT0H", "value": None}]},
        "temperature": {"uom": "wmoUnit:degF", "values": [{"validTime": "2026-10-27T03:00:00+00:00/PT1H", "value": 50}]},
    }}
    _, rows = fs.nws_rows(grid, "x", 72)
    v = by_var(rows)
    assert [r["value"] for r in v["wind_speed_ms"]] == [10.0, 10.0]
    assert len(v["precip_mm"]) == 6 and all(r["value"] == 1.0 for r in v["precip_mm"])
    assert "snowfall_mm" not in v
    assert v["temperature_c"][0]["value"] == 10.0


def test_nws_amount_with_an_unknown_unit_is_dropped_not_guessed():
    grid = {"properties": {"updateTime": "2026-10-27T00:36:38+00:00",
                           "quantitativePrecipitation": {"uom": "wmoUnit:in", "values": [
                               {"validTime": "2026-10-27T01:00:00+00:00/PT1H", "value": 1}]}}}
    assert fs.nws_rows(grid, "x", 72)[1] == []


def test_open_meteo_rows_per_model_with_shifted_amounts():
    issue = datetime(2026, 10, 27, 5, 0, tzinfo=UTC)
    rows = fs.om_rows(fx_json("om_fc.json"), "clifton_park", ["best_match", "gfs_seamless", "ecmwf_ifs025"], issue, 72)
    assert {r["model"] for r in rows} == {"best_match", "gfs_seamless", "ecmwf_ifs025"}
    assert all(r["source"] == "open-meteo" and r["issue_time"] == datetime(2026, 10, 27, 5) for r in rows)
    temp = sorted((r for r in rows if r["variable"] == "temperature_c" and r["model"] == "gfs_seamless"),
                  key=lambda r: r["valid_time"])
    assert [r["valid_time"].hour for r in temp] == [5, 6, 7, 8, 9, 10] and temp[0]["value"] == 9.4
    # precipitation is "the hour before": its 05:00 value belongs to the hour starting 04:00, before the issue hour, so
    # it is dropped, and the 06:00 value is for the hour starting 05:00
    prec = sorted((r for r in rows if r["variable"] == "precip_mm" and r["model"] == "gfs_seamless"), key=lambda r: r["valid_time"])
    assert prec[0]["valid_time"] == datetime(2026, 10, 27, 5) and len(prec) == 5
    best_prob = [r for r in rows if r["variable"] == "precip_prob" and r["model"] == "best_match"]
    assert all(r["kind"] == "probability" and 0 <= r["value"] <= 1 for r in best_prob)


def test_open_meteo_single_model_answer_has_no_suffix():
    data = {"hourly": {"time": ["2026-10-27T05:00", "2026-10-27T06:00"], "temperature_2m": [1.0, 2.0],
                       "snowfall": [0.1, None]}}
    rows = fs.om_rows(data, "x", ["best_match"], datetime(2026, 10, 27, 5, tzinfo=UTC), 72)
    assert [r["value"] for r in rows if r["variable"] == "temperature_c"] == [1.0, 2.0]
    assert not [r for r in rows if r["variable"] == "snowfall_mm"]       # 0.1 cm is valid 04:00 (before issue); None skipped


def test_jason_model_rows_validate_each_forecast():
    items = [
        {"model": "xgb_v1", "issue_time": "2026-10-27T06:00:00Z", "valid_time": "2026-10-27T09:30:00Z",
         "variable": "precip_prob", "value": 0.7},
        {"model": "xgb_v1", "issue_time": "2026-10-27T06:00:00Z", "valid_time": "2026-10-27T10:00:00Z",
         "variable": "temperature_c", "value": 11.5, "location": "clifton_park"},
        {"model": "xgb_v1", "issue_time": "2026-10-27T06:00:00Z", "valid_time": "2026-10-27T10:00:00Z",
         "variable": "precip_prob", "value": 70},                      # not a probability
        {"model": "xgb_v1", "issue_time": "2026-10-27T06:00:00Z", "valid_time": "2026-10-27T10:00:00Z",
         "variable": "mood", "value": 1},                              # unknown variable
        {"model": "xgb_v1", "issue_time": "2026-10-27T06:00:00Z", "valid_time": "2026-10-26T10:00:00Z",
         "variable": "temperature_c", "value": 1},                     # valid before issue
        {"issue_time": "2026-10-27T06:00:00Z"},
    ]
    rows, bad = fs.model_rows(items, "clifton_park")
    assert bad == 4 and len(rows) == 2
    assert rows[0]["source"] == "jason_model" and rows[0]["kind"] == "probability"
    assert rows[0]["valid_time"] == datetime(2026, 10, 27, 9) and rows[0]["lead_hours"] == 3


# ---- running the logger -----------------------------------------------------------------------------------

def routes(**over):
    r = {"/points/": fx_json("points.json"), "/gridpoints/": fx_json("nws_grid.json"),
         "api.open-meteo.com/v1/forecast": fx_json("om_fc.json")}
    r.update(over)
    return list(r.items())


def test_run_logs_both_sources_and_a_second_run_changes_nothing():
    db, cfg = FakeDb(), make_cfg()
    res = fl.run_forecast(cfg, db, FakeClient(routes()), now=NOW)
    assert res.ok and " PASS " in res.line() and "nws_issue=2026-10-27T00:36Z" in res.line()
    n = db.count("forecast")
    assert n > 300
    snap = {k: dict(v) for k, v in db.tables["forecast"].items()}
    res2 = fl.run_forecast(cfg, db, FakeClient(routes()), now=NOW + timedelta(minutes=5))
    assert res2.ok and db.count("forecast") == n and db.tables["forecast"] == snap
    assert len(db.fetch_log) == 4 and db.fetch_log[0][0] == "nws"


def test_nws_failure_does_not_stop_open_meteo():
    db = FakeDb()
    res = fl.run_forecast(make_cfg(), db, FakeClient(routes(**{"/points/": http_err("http_503")})), now=NOW)
    assert not res.ok and "nws@clifton_park=ERR:http_503" in res.line()
    assert {k[0:2] for k in db.tables["forecast"]} == {("open-meteo", "best_match"), ("open-meteo", "gfs_seamless"),
                                                      ("open-meteo", "ecmwf_ifs025")}


def test_open_meteo_failure_does_not_stop_nws_and_is_logged():
    db = FakeDb()
    res = fl.run_forecast(make_cfg(), db, FakeClient(routes(**{"api.open-meteo.com/v1/forecast": http_err("timeout")})), now=NOW)
    assert "open-meteo@clifton_park=ERR:timeout" in res.line() and db.count("forecast") > 0
    assert [a[-1] for a in db.fetch_log] == ["ok", "timeout"]


def test_bad_points_answer_is_reported_not_crashed():
    res = fl.run_forecast(make_cfg(), FakeDb(), FakeClient(routes(**{"/points/": {"properties": {"forecastGridData": "https://evil.example/x"}}})), now=NOW, only="nws")
    assert "nws@clifton_park=ERR:bad_points_answer" in res.line()


def test_database_down_fails_before_any_request():
    client = FakeClient(routes())
    res = fl.run_forecast(make_cfg(), FakeDb(open_error="db_1045"), client, now=NOW)
    assert not res.ok and "error=db_1045" in res.line() and client.calls == []


def test_only_one_source():
    client = FakeClient(routes())
    fl.run_forecast(make_cfg(), FakeDb(), client, now=NOW, only="open-meteo")
    assert client.urls("/points/") == [] and len(client.urls("open-meteo")) == 1


def test_import_model_stores_valid_rows_only():
    db = FakeDb()
    items = [{"model": "m", "issue_time": "2026-10-27T06:00:00Z", "valid_time": "2026-10-27T07:00:00Z",
              "variable": "temperature_c", "value": 3}, {"bogus": 1}]
    stored, bad = fl.import_model(make_cfg(), db, items)
    assert (stored, bad) == (1, 1) and db.count("forecast") == 1
