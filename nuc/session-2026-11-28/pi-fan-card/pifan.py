"""Patch a COPY of home_v2.py: the Pi 5 fan (and the Pi CPU temperature) on the Fans & temps card (2026-11-28)."""
import pathlib
import sys

p = pathlib.Path(sys.argv[1])
s = p.read_text()


def sub(old, new):
    global s
    assert s.count(old) == 1, old[:70]
    s = s.replace(old, new)


sub('''TEMPS = [("cpu", "CPU", (20, 100), 84), ("gpu", "GPU", (20, 100), 86)]
''', '''TEMPS = [("cpu", "CPU", (20, 100), 84), ("gpu", "GPU", (20, 100), 86)]
# 2026-11-28 (Jason: "put the Pi's fan speed on my card page", after fitting the Pi 5 Active Cooler): node_exporter
# on the Pi already exports node_hwmon_fan_rpm{chip="platform_cooling_fan"} (1,950 rpm at 50 C, pwm 75 of 255).
# The Pi firmware stops the fan when it is cool, so 0 rpm is "resting" below PI["fan_hot"], "stopped" (red) above.
PI = {"fan_top": 8000,     # bar top rpm (the Active Cooler tops out near 8,000)
      "fan_hot": 60,       # fan at 0 rpm while the Pi is over this C: red
      "hot": 80}           # Pi CPU over this C: red (it throttles at 85)
''')

sub('''    nas_ok = _prom("max_over_time(hw_nas_ok[2h])")
''', '''    nas_ok = _prom("max_over_time(hw_nas_ok[2h])")
    pi_fan = _prom('node_hwmon_fan_rpm{job="pi",chip="platform_cooling_fan"}')
    pi_temp = _prom('max(node_hwmon_temp_celsius{job="pi"})')
''')
sub('''            "gpu_starts": starts, "parks": parks, "nas_ok": v(nas_ok[0]) if nas_ok else 0,
''', '''            "gpu_starts": starts, "parks": parks, "nas_ok": v(nas_ok[0]) if nas_ok else 0,
            "pi_fan": v(pi_fan[0]) if pi_fan else None, "pi_temp": v(pi_temp[0]) if pi_temp else None,
''')

sub('''    rows += drive_rows(r.get("smart"), r.get("nas"), r.get("parks"))
''', '''    rows += pi_rows(r.get("pi_fan"), r.get("pi_temp"))   # after the PC stale rule: the Pi has its own exporter
    rows += drive_rows(r.get("smart"), r.get("nas"), r.get("parks"))
''')

sub('''def hw_rows(r):
''', '''def pi_rows(fan, temp):
    """The Pi 5's fan and CPU temperature (2026-11-28). The PC's stale rule does not apply: these come from the Pi.
    None = no reading (the Pi is off or its exporter is not answering), shown as a dash, never a fake 0."""
    if fan is None:
        fst, fword, fdet = "unknown", "no reading", None
    elif fan == 0 and temp is not None and temp > PI["fan_hot"]:
        fst, fword, fdet = "bad", "stopped", f"Pi at {temp:.0f} °C"
    elif fan == 0:
        fst, fword, fdet = "ok", "resting", "the Pi is cool, so its fan is off"
    else:
        fst, fword, fdet = "ok", "normal", None
    rows = [_row("Fans", "Pi 5 fan", fan, "rpm", fst, fword, (0, PI["fan_top"]), detail=fdet)]
    if fst == "bad":
        rows[-1]["crash"] = True
    if temp is None:
        tst, tword, tdet = "unknown", "no reading", None
    elif temp > PI["hot"]:
        tst, tword, tdet = "bad", "too hot", f"alert above {PI['hot']} °C"
    else:
        tst, tword, tdet = "ok", "normal", None
    rows.append(_row("Temperatures", "Pi 5 CPU", temp, "°C", tst, tword, (20, 90), (None, PI["hot"]), tdet))
    return rows


def hw_rows(r):
''')
p.write_text(s)
print("patched")
