"""AFK 12-18 (Jason: "a non API one ... that can feed the background"): a pollen estimate from the weather the page
already reads (Open-Meteo, no key, no scraping). Rule (a guess, not a count): season base (spring 1, summer .7,
Aug-Oct ragweed .5, else .35 / winter 0) x warmth (none under 45 F, full from 62 F) x rain (raining now .2, over
5 mm in the last 2 days .5) x humid air (>85 % .7) x breeze (5-20 mph 1.15) -> off / low / medium / high.
Only with a saved location (no location = the engine's season guess). The Outside frame copies it to data-pollen,
which the engine already reads (living.js pollenAmt). Run in the app folder.
"""
import sys
def sub(p, pairs):
    s = open(p, encoding="utf-8").read()
    for a, b in pairs:
        if s.count(a) != 1:
            sys.exit(f"{p}: count {s.count(a)}: {a[:50]}")
        s = s.replace(a, b)
    open(p, "w", encoding="utf-8").write(s)
sub("screen.js", [
    ('"&current=temperature_2m,weather_code,wind_speed_10m,is_day,cloud_cover&daily=sunset&timezone=auto',
     '"&current=temperature_2m,weather_code,wind_speed_10m,is_day,cloud_cover,relative_humidity_2m&daily=sunset,precipitation_sum&past_days=2&timezone=auto'),
    ("const now = new Date(), sunset = new Date(j.daily.sunset[0]);",
     "const now = new Date(), di = Math.max(0, j.daily.time.indexOf(c.time.slice(0, 10))), sunset = new Date(j.daily.sunset[di]);   // past_days: today is not [0]"),
    ("      wxNow = { icon, mph: c.wind_speed_10m, lat: loc.lat, lng: loc.lon };",
     "      wxNow = { icon, mph: c.wind_speed_10m, lat: loc.lat, lng: loc.lon, pollen: pollenGuess(now, c, wx, j.daily.precipitation_sum.slice(Math.max(0, di - 2), di + 1)) };"),
    ("  /* ---------- picture ---------- */",
     "  // 12-18 pollen estimate from the weather (no pollen feed exists for free in the US): a guess that moves the way\n"
     "  // pollen does - high on warm, dry, breezy spring days, low after rain and in the cold.\n"
     "  function pollenGuess(now, c, wx, rainDays) {\n"
     "    const m = now.getMonth(), t = c.temperature_2m, mph = c.wind_speed_10m;\n"
     "    let p = m >= 2 && m <= 4 ? 1 : m >= 5 && m <= 6 ? .7 : m >= 7 && m <= 9 ? .5 : m === 10 ? .35 : 0;\n"
     "    p *= Math.max(0, Math.min(1, (t - 45) / 17));\n"
     "    if (wx === \"rain\" || wx === \"storm\" || wx === \"hail\") p *= .2; else if (rainDays.reduce((a, b) => a + (b || 0), 0) > 5) p *= .5;\n"
     "    if (c.relative_humidity_2m > 85) p *= .7;\n"
     "    if (mph >= 5 && mph <= 20) p = Math.min(1, p * 1.15);\n"
     "    return p < .1 ? \"off\" : p < .35 ? \"low\" : p < .65 ? \"medium\" : \"high\";\n"
     "  }\n\n"
     "  /* ---------- picture ---------- */"),
])
sub("living-screen.js", [
    ("() => { try { return window.parent !== window && window.parent.ScreenWX ? window.parent.ScreenWX() : null; } catch (e) { return null; } };",
     "() => { try { const w = window.parent !== window && window.parent.ScreenWX ? window.parent.ScreenWX() : null;\n"
     "    if (w && w.pollen) box.dataset.pollen = w.pollen; else delete box.dataset.pollen;   // 12-18 weather-based pollen estimate\n"
     "    return w; } catch (e) { return null; } };"),
])
print("ok")
