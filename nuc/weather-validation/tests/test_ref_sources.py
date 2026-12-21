from datetime import date, datetime

import ref_sources as src
from conftest import fx_json, fx_text


def test_iem_real_albany_fixture():
    rows = src.iem_rows(fx_text("iem_alb.csv"), "KALB", 86.9)
    assert len(rows) == 48
    r = rows[0]
    assert r["station_id"] == "KALB" and r["source"] == "iem_asos"
    assert r["obs_time"] == datetime(2026, 10, 24, 1, 0)                 # 00:51Z rounds to the 01:00 hour, UTC
    assert r["temperature_c"] == 5.0 and r["dew_point_c"] == -1.667
    assert r["humidity_pct"] == 62.02 and r["wind_dir_deg"] == 310.0
    assert r["wind_speed_ms"] == 1.543                                    # 3 kt
    assert r["precip_mm"] == 0.0 and r["sea_level_pressure_hpa"] == 1031.9
    assert 1015 < r["pressure_hpa"] < 1025                                 # reduced to station level
    assert r["visibility_m"] == 16093.44 and r["cloud_cover_pct"] == 18.0
    assert round(r["feels_like_c"], 2) == 3.88
    assert "wind_gust_ms" not in r and "snow_depth_mm" not in r            # empty in the file -> not written
    assert [x["obs_time"] for x in rows] == sorted(x["obs_time"] for x in rows)


def test_iem_trace_precip_multiple_layers_and_closest_report_wins():
    text = ("station,valid,tmpf,p01i,skyc1,skyc2,skyc3,snowdepth,gust\n"
            "ALB,2026-01-05 12:51,30.00,T,FEW,BKN,,2.0,20.00\n"
            "ALB,2026-01-05 13:05,31.00,0.10,CLR,,,,\n"          # closer to 13:00 than 12:51 is
            "ALB,2026-01-05 14:51,32.00,0.05,OVC,,,,\n"
            "ALB,bad date,32.00,0.05,OVC,,,,\n")
    rows = src.iem_rows(text, "KALB", 0)
    assert len(rows) == 2
    assert rows[0]["obs_time"] == datetime(2026, 1, 5, 13) and rows[0]["temperature_c"] == round((31 - 32) * 5 / 9, 3)
    assert rows[0]["precip_mm"] == 2.54 and rows[0]["cloud_cover_pct"] == 0.0
    assert "snow_depth_mm" not in rows[0]
    t = src.iem_rows("station,valid,tmpf,p01i,skyc1,skyc2,skyc3,snowdepth,gust\nALB,2026-01-05 12:51,30,T,FEW,BKN,,2.0,20\n", "KALB", 0)[0]
    assert t["precip_mm"] == 0.0 and t["cloud_cover_pct"] == 75.0
    assert t["snow_depth_mm"] == 50.8 and t["wind_gust_ms"] == 10.289


def test_iem_empty_or_header_only():
    assert src.iem_rows("", "X", 0) == []
    assert src.iem_rows("station,valid,tmpf\n", "X", 0) == []


def test_iem_url_asks_for_routine_reports_in_utc_and_includes_the_end_day():
    u = src.iem_url("ALB", date(2026, 10, 1), date(2026, 10, 3))
    assert u.startswith("https://mesonet.agron.iastate.edu/") and "station=ALB" in u
    assert "sts=2026-10-01T00%3A00Z" in u and "ets=2026-10-04T00%3A00Z" in u
    assert "report_type=3" in u and "tz=Etc%2FUTC" in u


def test_ghcnd_albany_fixture_is_metric_with_events_and_direction():
    rows = src.ghcnd_rows(fx_json("ghcnd_USW00014735.json"), "KALB")
    assert len(rows) == 6
    a = rows[0]
    assert a["obs_date"] == date(2026, 10, 18) and a["source"] == "ghcnd"
    assert a["temp_max_c"] == 14.4 and a["temp_min_c"] == -1.7 and a["temp_avg_c"] == 6.35
    assert a["precip_mm"] == 0.0 and a["snowfall_mm"] == 0.0 and a["wind_avg_ms"] == 0.6
    assert a["wind_peak_ms"] == 7.2 and a["wind_dir_deg"] == 170.0
    assert rows[1]["events"] == "fog"


def test_ghcnd_cocorahs_station_has_only_precip_and_snow_and_empty_answer_is_fine():
    rows = src.ghcnd_rows(fx_json("ghcnd_US1NYSC0002.json"), "US1NYSC0002")
    assert rows and all(set(r) == {"station_id", "source", "obs_date", "precip_mm", "snowfall_mm"} for r in rows)
    assert src.ghcnd_rows(fx_json("ghcnd_USC00307484.json"), "X") == []
    assert src.ghcnd_rows([{"DATE": "oops", "TMAX": "5"}, {"TMAX": "5"}, {"DATE": "2026-01-01"}], "X") == []


def test_ghcnd_url_asks_for_metric_units():
    u = src.ghcnd_url("USW00014735", date(2026, 10, 1), date(2026, 10, 27))
    assert "units=metric" in u and "stations=USW00014735" in u and "startDate=2026-10-01" in u


def test_open_meteo_hourly_units_and_missing_values():
    rows = src.om_hourly_rows(fx_json("om_archive.json"), "KALB")
    assert len(rows) == 72
    r = rows[0]
    assert r["obs_time"] == datetime(2026, 10, 20, 0, 0) and r["source"] == "openmeteo_archive"
    assert r["temperature_c"] == 10.1 and r["pressure_hpa"] == 1015.9 and r["sea_level_pressure_hpa"] == 1026.2
    assert r["soil_temp_c"] == 11.0 and r["soil_moisture"] == 0.301 and r["wind_speed_ms"] == 0.47
    assert r["snowfall_mm"] == 0.0 and r["snow_depth_mm"] == 0.0
    assert "visibility_m" not in r                                          # null in the answer
    snow = {"hourly": {"time": ["2026-01-01T00:00"], "snowfall": [0.3], "snow_depth": [0.12]}}
    s = src.om_hourly_rows(snow, "X")[0]
    assert s["snowfall_mm"] == 3.0 and s["snow_depth_mm"] == 120.0


def test_open_meteo_daily():
    rows = src.om_daily_rows(fx_json("om_archive.json"), "KALB")
    assert [r["obs_date"] for r in rows] == [date(2026, 10, 20), date(2026, 10, 21), date(2026, 10, 22)]
    assert rows[0]["temp_max_c"] == 16.9 and rows[0]["wind_peak_ms"] == 5.01 and rows[0]["wind_gust_ms"] == 11.3
    d = {"daily": {"time": ["2026-01-01"], "snowfall_sum": [1.5]}}
    assert src.om_daily_rows(d, "X")[0]["snowfall_mm"] == 15.0
    assert src.om_hourly_rows({}, "X") == [] and src.om_daily_rows({}, "X") == []
