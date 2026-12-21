# 12-18 audit fix: weather fetch gets a 15 s timeout + HTTP status check; on failure the time of day still follows the clock.
import sys
p = sys.argv[1]; s = open(p, encoding="utf-8", newline="").read()
a = 'const j = await (await fetch(u)).json(), c = j.current, code = c.weather_code;'
b = 'const r = await fetch(u, { signal: AbortSignal.timeout(15e3) }); if (!r.ok) throw new Error("weather " + r.status);\n      const j = await r.json(), c = j.current, code = c.weather_code;'
c1 = '} catch (e) { live = Object.assign({}, live, { season: seasonOf(new Date()), text: "Weather unavailable" }); }'
c2 = '} catch (e) { const h = new Date().getHours();   // offline: keep the last weather, but let the clock move day/evening/night\n      live = Object.assign({}, live, { season: seasonOf(new Date()), time: h < 6 || h >= 20 ? "night" : h >= 17 ? "evening" : "day", text: "Weather unavailable" }); }'
assert s.count(a) == 1 and s.count(c1) == 1
s = s.replace(a, b).replace(c1, c2)
open(p, "w", encoding="utf-8", newline="").write(s); print("ok")
