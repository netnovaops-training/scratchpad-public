import pytest

import discover
import validation
from common import ConfigError, haversine_km, load_config, load_secrets
from conftest import ROOT, fx_json, make_cfg

SECRET = "s3cret-Pa55-DO-NOT-LEAK"


def write(tmp_path, name, text):
    p = tmp_path / name
    p.write_text(text, encoding="utf-8")
    return p


def test_shipped_config_is_valid():
    c = make_cfg()
    ids = [s["id"] for s in c.stations]
    assert ids[:2] == ["HOME", "KALB"] and len(ids) == 10 and len(set(ids)) == 10
    assert c.sect("score")["truth_station"] == "KALB"
    assert c.user_agent() == "(garden-for-all-weather-validation, tests)"
    kalb = next(s for s in c.stations if s["id"] == "KALB")
    assert 10 < haversine_km(c.home_lat, c.home_lon, kalb["lat"], kalb["lon"]) < 13
    for s in c.stations:        # the config promises "within about 50 km"
        assert haversine_km(c.home_lat, c.home_lon, s["lat"], s["lon"]) < 50


def test_contact_is_required_not_invented():
    c = load_config(ROOT / "config.toml", env={})
    with pytest.raises(ConfigError, match="WEATHER_CONTACT"):
        c.user_agent()


def test_three_database_logins_from_a_secrets_file_and_env_wins(tmp_path):
    f = write(tmp_path, "s.env", f"REF_DB_HOST=rh\nREF_DB_USER=ru\nREF_DB_PASSWORD='{SECRET}'\nFC_DB_HOST=fh\nFC_DB_USER=fu\n"
                                 f"FC_DB_PASSWORD={SECRET}\nFC_DB_NAME=forecast_log\nGARDEN_DB_HOST=gh\nGARDEN_DB_USER=ro\n"
                                 f"GARDEN_DB_PASSWORD={SECRET}\nWEATHER_CONTACT=me@example.org\n")
    c = load_config(ROOT / "config.toml", env={"WEATHER_SECRETS_FILE": str(f), "REF_DB_HOST": "envhost"})
    assert (c.ref_db.host, c.ref_db.user, c.ref_db.name) == ("envhost", "ru", "weather_reference")
    assert (c.fc_db.host, c.fc_db.name) == ("fh", "forecast_log")
    assert (c.garden_db.host, c.garden_db.name, c.garden_db.port) == ("gh", "juns_garden_db", 3306)
    assert c.contact == "me@example.org"
    for text in (repr(c), repr(c.ref_db), str(c.fc_db), repr(c.garden_db)):
        assert SECRET not in text


def test_missing_database_settings_are_reported_without_values():
    c = load_config(ROOT / "config.toml", env={"REF_DB_HOST": "h"})
    assert c.ref_db is None and c.fc_db is None
    with pytest.raises(ConfigError, match="'ref'"):
        c.need("ref")


def test_missing_secrets_file(tmp_path):
    with pytest.raises(ConfigError, match="not found"):
        load_secrets(tmp_path / "nope")


@pytest.mark.parametrize("old,new,msg", [
    ('name = "clifton_park"', 'name = "A B"', "home.name"),
    ("lat = 42.8496", "lat = 99", "out of range"),
    ('timezone = "America/New_York"', 'timezone = "../x"', "timezone"),
    ("max_chunks_per_run = 3", "max_chunks_per_run = 0", "max_chunks_per_run"),
    ("delay_seconds = 2.0", "delay_seconds = 0.5", "delay_seconds"),
    ("daily_years = 5", "daily_years = -1", "whole number"),
    ('truth_station = "KALB"', 'truth_station = "NOPE"', "truth_station"),
    ('ghcnd = "USW00014735"', 'ghcnd = "usw 1"', "bad ghcnd"),
    ('id = "KSCH"', 'id = "KALB"', "duplicate"),
    ('iem = "SCH"\nrole', 'role', "needs at least one"),
])
def test_bad_config_is_rejected(tmp_path, old, new, msg):
    text = (ROOT / "config.toml").read_text(encoding="utf-8")
    assert old in text
    with pytest.raises(ConfigError, match=msg):
        load_config(write(tmp_path, "c.toml", text.replace(old, new, 1)), env={})


def test_unreadable_config(tmp_path):
    with pytest.raises(ConfigError):
        load_config(tmp_path / "missing.toml", env={})
    with pytest.raises(ConfigError):
        load_config(write(tmp_path, "bad.toml", "[[[ nope"), env={})


def test_discover_ranks_nearby_active_stations_and_prints_toml():
    from datetime import date
    rows = discover.parse_stations(fx_json("ncei_search.json"), 42.8496, -73.802, 50, date(2026, 10, 27))
    assert rows[0][1] in ("US1NYAB0077", "USW00014735") and rows == sorted(rows)
    assert {r[1] for r in rows} >= {"USW00014735", "USC00307484", "US1NYSC0002"}
    assert all(r[0] <= 50 for r in rows)
    assert discover.parse_stations(fx_json("ncei_search.json"), 42.8496, -73.802, 5, date(2026, 10, 27)) == []
    toml = discover.as_toml(rows[:1])
    assert toml.startswith("[[station]]") and 'ghcnd = "' in toml
    assert "bbox=" in discover.search_url(42.85, -73.8, 50, date(2026, 10, 27))


def test_cli_config_errors_exit_2_and_never_print_secrets(tmp_path, capsys, monkeypatch):
    sec = write(tmp_path, "s.env", f"REF_DB_HOST=h\nREF_DB_USER=u\nREF_DB_PASSWORD={SECRET}\n")
    monkeypatch.setenv("WEATHER_SECRETS_FILE", str(sec))
    monkeypatch.setenv("CONFIG_FILE", str(ROOT / "config.toml"))
    monkeypatch.delenv("WEATHER_CONTACT", raising=False)
    assert validation.main(["reference", "once"]) == 2
    assert "FAIL config=" in capsys.readouterr().out
    monkeypatch.setenv("WEATHER_CONTACT", "x")
    assert validation.main(["forecast", "once"]) == 2           # forecast database not configured
    out = capsys.readouterr().out
    assert "FAIL config=" in out and SECRET not in out
    assert validation.main(["config-check"]) == 0
    assert SECRET not in capsys.readouterr().out


def test_healthcheck_follows_the_status_file(tmp_path, monkeypatch):
    from datetime import datetime, timezone
    import time
    st = tmp_path / "st"
    monkeypatch.setenv("STATUS_FILE", str(st))
    monkeypatch.setenv("CONFIG_FILE", str(ROOT / "config.toml"))
    assert validation.main(["healthcheck"]) == 1
    validation.write_status(str(st), True, datetime.now(timezone.utc))
    assert validation.main(["healthcheck"]) == 0
    validation.write_status(str(st), False, datetime.now(timezone.utc))      # a FAIL keeps the last PASS time
    assert validation.main(["healthcheck"]) == 0
    st.write_text('{"ts": 1, "ok": true, "last_pass_ts": 1}')
    assert validation.main(["healthcheck"]) == 1


def test_loop_collects_first_waits_the_right_time_and_survives_a_crash(tmp_path, capsys):
    from datetime import datetime, timezone

    class Stop:
        def __init__(self):
            self.waits = []

        def is_set(self):
            return False

        def wait(self, t):
            self.waits.append(t)
    results = iter([("L1 PASS", True, datetime.now(timezone.utc), True), RuntimeError("boom"),
                    ("L3 PASS", True, datetime.now(timezone.utc), False)])

    def step():
        r = next(results)
        if isinstance(r, Exception):
            raise r
        return r
    cfg = make_cfg(STATUS_FILE=str(tmp_path / "st"))
    stop = Stop()
    validation.loop(cfg, step, lambda ok, behind: 600 if (ok and behind) else (0 if not ok else 3600), stop, max_cycles=3)
    out = capsys.readouterr().out.strip().splitlines()
    assert out[0] == "L1 PASS" and "FAIL error=unexpected_RuntimeError" in out[1] and out[2] == "L3 PASS"
    assert stop.waits == [600, 0]                    # catching up -> short wait; after a failure the lambda decides


def test_seconds_until_next_run_hour():
    from datetime import datetime, timezone
    now = datetime(2026, 10, 27, 5, 30, tzinfo=timezone.utc)
    assert validation.seconds_until(7, now) == 90 * 60
    assert validation.seconds_until(5, now) == 23.5 * 3600
