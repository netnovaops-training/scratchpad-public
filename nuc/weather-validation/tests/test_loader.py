from datetime import date, datetime, timedelta, timezone

import reference_loader as rl
from conftest import FakeClient, FakeDb, fx_json, fx_text, http_err, make_cfg, small_stations

UTC = timezone.utc
NOW = datetime(2026, 10, 27, 6, 0, tzinfo=UTC)
TODAY = NOW.date()


def routes(**over):
    r = {
        "daily-summaries&stations=USW00014735": fx_json("ghcnd_USW00014735.json"),
        "daily-summaries&stations=US1NYSC0002": fx_json("ghcnd_US1NYSC0002.json"),
        "asos.py": fx_text("iem_alb.csv"),
        "archive-api.open-meteo.com": lambda url: fx_json("om_archive.json"),
    }
    r.update(over)
    return list(r.items())


def cfg_small(**env):
    return make_cfg(stations=small_stations(), **env)


def run(db, client=None, cfg=None, **kw):
    return rl.run_reference(cfg or cfg_small(), db, client or FakeClient(routes()), now=NOW, **kw)


# ---- planning ------------------------------------------------------------------------------------------

def spec(**kw):
    return rl.JobSpec(**{"name": "x", "chunk_days": 60, "overlap_days": 2, "lag_days": 0, "back_days": 730, **kw})


def test_first_chunk_starts_at_the_bounded_horizon():
    start, end, target = rl.plan_first_chunk(None, TODAY, spec())
    assert target == TODAY and start == TODAY - timedelta(days=729)
    assert end == start + timedelta(days=59)


def test_resume_rereads_the_overlap_but_never_goes_before_the_horizon():
    start, _, _ = rl.plan_first_chunk(date(2026, 10, 20), TODAY, spec())
    assert start == date(2026, 10, 18)
    start, _, _ = rl.plan_first_chunk(date(2020, 1, 1), TODAY, spec())            # ancient state: bounded anyway
    assert start == TODAY - timedelta(days=729)


def test_caught_up_means_one_small_refresh_chunk():
    start, end, target = rl.plan_first_chunk(TODAY, TODAY, spec())
    assert (start, end) == (TODAY - timedelta(days=2), TODAY)


def test_archive_lag_keeps_the_end_in_the_past():
    _, end, target = rl.plan_first_chunk(TODAY - timedelta(days=5), TODAY, spec(lag_days=3, overlap_days=1))
    assert target == TODAY - timedelta(days=3) and end == target


def test_specs_follow_config_years_and_days_override(monkeypatch):
    s = rl.job_specs(cfg_small())
    assert s["ghcnd_daily"].back_days == 5 * 365 and s["iem_asos_hourly"].back_days == 2 * 365
    s = rl.job_specs(cfg_small(REF_DAILY_DAYS="10", REF_HOURLY_DAYS="3"))
    assert s["ghcnd_daily"].back_days == 10 and s["openmeteo_hourly"].back_days == 3


# ---- running -------------------------------------------------------------------------------------------

def test_small_history_load_covers_every_job_and_station():
    db = FakeDb()
    res = run(db, cfg=cfg_small(REF_DAILY_DAYS="10", REF_HOURLY_DAYS="3"))
    assert res.ok and res.behind == 0 and " PASS " in res.line()
    jobs = {(j.job, j.station) for j in res.jobs}
    assert jobs == {("ghcnd_daily", "KALB"), ("iem_asos_hourly", "KALB"), ("openmeteo_hourly", "KALB"),
                    ("openmeteo_daily", "KALB"), ("ghcnd_daily", "US1NYSC0002")}
    assert db.count("obs_hourly") == 48 + 72 and db.count("obs_daily") == 6 + 3 + 6
    assert db.state[("ghcnd_daily", "KALB")]["through"] == TODAY
    assert db.state[("openmeteo_daily", "KALB")]["through"] == TODAY - timedelta(days=3)
    assert db.count("station") == 2


def test_rerun_is_idempotent_and_incremental():
    db = FakeDb()
    cfg = cfg_small(REF_DAILY_DAYS="10", REF_HOURLY_DAYS="3")
    run(db, cfg=cfg)
    snap = {t: {k: dict(v) for k, v in rows.items()} for t, rows in db.tables.items()}
    client = FakeClient(routes())
    res = run(db, client, cfg=cfg)
    assert res.ok and db.tables == snap
    # caught up: one small refresh per job, not another full load
    ghcnd = client.urls("daily-summaries&stations=USW00014735")
    assert len(ghcnd) == 1 and f"startDate={(TODAY - timedelta(days=7)).isoformat()}" in ghcnd[0]


def test_first_run_is_bounded_by_chunks_and_resumes_where_it_stopped():
    db = FakeDb()
    cfg = cfg_small(REF_HOURLY_DAYS="400")                     # 400 days / 60-day chunks = 7 chunks
    client = FakeClient(routes())
    res = run(db, client, cfg=cfg, only_station="KALB", only_job="iem_asos_hourly")
    assert res.jobs[0].chunks == 3 and res.behind == 1                            # max_chunks_per_run
    first_through = db.state[("iem_asos_hourly", "KALB")]["through"]
    assert first_through == TODAY - timedelta(days=399) + timedelta(days=3 * 60 - 1)
    assert len(client.urls("asos.py")) == 3
    res2 = run(db, FakeClient(routes()), cfg=cfg, only_station="KALB", only_job="iem_asos_hourly")
    assert res2.jobs[0].chunks == 3 and db.state[("iem_asos_hourly", "KALB")]["through"] > first_through
    for _ in range(3):
        res2 = run(db, FakeClient(routes()), cfg=cfg, only_station="KALB", only_job="iem_asos_hourly")
    assert res2.behind == 0 and db.state[("iem_asos_hourly", "KALB")]["through"] == TODAY


def test_a_failing_job_is_reported_and_the_others_still_run():
    db = FakeDb()
    res = run(db, FakeClient(routes(**{"daily-summaries&stations=USW00014735": http_err("http_503")})),
              cfg=cfg_small(REF_DAILY_DAYS="10", REF_HOURLY_DAYS="3"))
    assert not res.ok and " FAIL " in res.line()
    assert "ghcnd_daily:KALB=ERR:http_503" in res.line()
    assert db.count("obs_hourly") > 0 and db.count("obs_daily") > 0
    assert ("ghcnd_daily", "KALB") not in db.state                               # failed job saved no progress


def test_unexpected_error_in_a_job_is_contained():
    res = run(FakeDb(), FakeClient(routes(**{"asos.py": lambda url: 1 / 0})),
              cfg=cfg_small(REF_DAILY_DAYS="10", REF_HOURLY_DAYS="3"))
    assert "iem_asos_hourly:KALB=ERR:unexpected_ZeroDivisionError" in res.line()


def test_database_down_fails_before_any_request():
    client = FakeClient(routes())
    res = run(FakeDb(open_error="db_2003"), client)
    assert not res.ok and "error=db_2003" in res.line() and client.calls == []


def test_progress_is_saved_after_each_chunk_even_if_a_later_chunk_fails():
    db = FakeDb()
    n = {"c": 0}

    def flaky(url):
        n["c"] += 1
        return fx_text("iem_alb.csv") if n["c"] <= 2 else http_err("timeout")
    res = run(db, FakeClient(routes(**{"asos.py": flaky})), cfg=cfg_small(REF_HOURLY_DAYS="400"),
              only_station="KALB", only_job="iem_asos_hourly")
    assert res.jobs[0].chunks == 2 and res.jobs[0].error == "timeout"
    assert db.state[("iem_asos_hourly", "KALB")]["through"] == TODAY - timedelta(days=399) + timedelta(days=2 * 60 - 1)


def test_station_filter_and_station_table_distance():
    db = FakeDb()
    run(db, cfg=cfg_small(REF_DAILY_DAYS="5", REF_HOURLY_DAYS="1"), only_station="US1NYSC0002")
    assert {k[0] for k in db.state} == {"ghcnd_daily"} and len(db.state) == 1
    kalb = db.tables["station"][("KALB",)]
    assert 10 < kalb["distance_km"] < 13 and kalb["iem_id"] == "ALB" and kalb["ghcnd_id"] == "USW00014735"


def test_empty_station_answer_still_advances_progress():
    db = FakeDb()
    cfg = make_cfg(stations=[s for s in make_cfg().stations if s["id"] == "USC00307484"], REF_DAILY_DAYS="10")
    res = run(db, FakeClient([("daily-summaries", fx_json("ghcnd_USC00307484.json"))]), cfg=cfg)
    assert res.ok and res.jobs[0].rows == 0 and db.state[("ghcnd_daily", "USC00307484")]["through"] == TODAY
