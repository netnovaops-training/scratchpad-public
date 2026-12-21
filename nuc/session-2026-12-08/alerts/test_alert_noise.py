"""Offline test of the 12-08 miner_watch / egress_watch quieting (fake readings, temp state, no mail).
Run on the NUC: python3 test_alert_noise.py ~/hwmon   -> ALL PASS"""
import importlib.util
import json
import sys
import tempfile
from pathlib import Path
from unittest import mock

HW = Path(sys.argv[1]).expanduser()
T = Path(tempfile.mkdtemp())


def load(name):
    spec = importlib.util.spec_from_file_location(name, HW / f"{name}.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


mw = load("miner_watch")
mw.STATE, mw.ALERT, mw.KNOWN = T / "m.json", T / "m.alert", T / "known.txt"
mw.KNOWN.write_text("caddy-nuc\nimage:aquasec/trivy\n")
mails = []


def run(ctrs, cpu=None):
    n = len(mails)
    with mock.patch.object(mw, "cpu_by_host", return_value=cpu or {"nuc": 10.0}), \
         mock.patch.object(mw, "containers", return_value=ctrs), \
         mock.patch.object(mw.subprocess, "run", side_effect=lambda *a, **k: mails.append(1)):
        mw.main()
    return len(mails) - n


base = {"caddy-nuc": "caddy:latest"}
fails = []
check = lambda ok, what: None if ok else fails.append(what)  # noqa: E731
check(run(dict(base, odd_name="alpine")) == 0, "one-off seen once must not mail")
check(run(base) == 0, "one-off gone: no cleared mail")
check(run(dict(base, scan_x="aquasec/trivy:latest")) == 0, "trusted image never alerts")
check(run(dict(base, scan_x="aquasec/trivy:latest")) == 0, "trusted image, 2nd run, no alert")
check(run(dict(base, miner="xmrig")) == 0, "miner run 1: wait")
check(run(dict(base, miner="xmrig")) == 1, "miner run 2: mail")
check(run(dict(base, miner="xmrig")) == 0, "miner still there: no repeat mail")
check(run(base) == 1, "miner gone: cleared mail")
check(run(base, cpu={"nuc": 95.0}) == 1, "CPU over limit mails at once")
check(run(base) == 1, "CPU back: cleared mail")
alert = mw.ALERT.read_text()
check("NEW: unknown container on the NUC: miner" in alert and "odd_name" not in alert, "alert text")

ew = load("egress_watch")
ew.STATE, ew.ALERT = T / "e.json", T / "e.alert"
emails = []


def erun(rate_mb, ts):
    """One run at time ts where the NIC sent rate_mb MB/s since the last run (300 s)."""
    st = json.loads(ew.STATE.read_text()) if ew.STATE.exists() else {}
    last = st.get("tx", {"bytes": 0})["bytes"]
    n = len(emails)
    with mock.patch.object(ew, "physical_tx", return_value=(last + int(rate_mb * 1e6 * 300), ["eno1"])), \
         mock.patch.object(ew, "caddy_top", return_value=[]), \
         mock.patch.object(ew.time, "time", return_value=ts), \
         mock.patch.object(ew.time, "localtime", return_value=ew.time.gmtime(12 * 3600)), \
         mock.patch.object(ew.subprocess, "run", side_effect=lambda *a, **k: emails.append(1)), \
         mock.patch("builtins.print"):
        ew.main()
    return len(emails) - n


t0 = 1_800_000_000
erun(0.01, t0)
check(erun(10, t0 + 300) == 0, "one 5-min burst: no mail")
check(erun(0.01, t0 + 600) == 0, "burst over: no cleared mail")
check(erun(10, t0 + 900) == 0, "sustained run 1: wait")
check(erun(10, t0 + 1200) == 1, "sustained run 2: mail")
check(erun(10, t0 + 1500) == 0, "still high: no repeat")
check(erun(0.01, t0 + 1800) == 1, "back to normal: cleared mail")
print("ALL PASS" if not fails else "FAIL: " + "; ".join(fails))
