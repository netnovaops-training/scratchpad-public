"""patch_wx_night.py - /home hourly weather: night hours show the moon, and the strip has 6 hours late at night too.

Evidence (12-09 04:12 signed-in shot of /home): 5 AM and 6 AM showed a sun in the dark (sunrise 7:1x). forecast()
asked Open-Meteo for the hourly weather code only, never is_day, so a clear night hour got the sun icon; the current
hour already had the is_day fix. Also forecast_days=1: after ~18:00 the strip had fewer than 6 hours (stopped at
midnight). Now: hourly is_day, sun -> moon and cloud-sun -> cloud at night; forecast_days=2 (daily [0] stays today).
Run on the NUC: python3 patch_wx_night.py (backup ~/backups/home-wx-20261209/home_v2.py), then restart wall_snapshot.
"""
import pathlib
import shutil

p = pathlib.Path.home() / "learning-src/home_v2.py"
b = pathlib.Path.home() / "backups/home-wx-20261209"
b.mkdir(parents=True, exist_ok=True)
shutil.copy2(p, b / p.name)
s = p.read_text()
pairs = [
    ('''"latitude": lat, "longitude": lon, "timezone": tz, "forecast_days": 1,''',
     '''"latitude": lat, "longitude": lon, "timezone": tz, "forecast_days": 2,   # 12-09: was 1 (strip ran out at midnight)'''),
    ('''        "hourly": "temperature_2m,weather_code,precipitation_probability"})''',
     '''        "hourly": "temperature_2m,weather_code,precipitation_probability,is_day"})'''),
    ('''    hours = [{"t": hr["time"][i][11:16], "temp": round(hr["temperature_2m"][i]),
              "icon": WMO.get(hr["weather_code"][i], ("", "cloud"))[1], "rain": hr["precipitation_probability"][i]}''',
     '''    def hour_icon(i):   # 12-09: a clear night hour showed the sun (5 AM, 6 AM): night uses the moon / plain cloud
        ic = WMO.get(hr["weather_code"][i], ("", "cloud"))[1]
        if not (hr.get("is_day") or [1] * len(hr["time"]))[i]:
            ic = {"sun": "moon", "cloud-sun": "cloud"}.get(ic, ic)
        return ic
    hours = [{"t": hr["time"][i][11:16], "temp": round(hr["temperature_2m"][i]),
              "icon": hour_icon(i), "rain": hr["precipitation_probability"][i]}'''),
]
for old, new in pairs:
    assert s.count(old) == 1, old[:60]
    s = s.replace(old, new)
p.write_text(s)
print("patched home_v2.py")
