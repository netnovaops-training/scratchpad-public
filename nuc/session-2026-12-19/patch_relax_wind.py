"""12-19 Jason: "always have wind blowing on the scenes in the relax" -> answer: light breeze minimum.
Engine gets an option minWind (default 0 = unchanged for /home and the ivy page); the relax screensaver
(living-screen.js) passes minWind .35: wind target never below a light breeze, calm/cloudy water uses the breeze
ripples (falls back to calm if a scene has none). Storms/wind still blow harder.
Usage: python3 patch_relax_wind.py <root> [--screen]   (root holds living/; --screen also patches living-screen.js)
"""
import sys
from pathlib import Path

root = Path(sys.argv[1])
screen = "--screen" in sys.argv


def edit(path, pairs):
    """In-place edit (r+ / truncate keeps the inode); every old string must appear exactly once."""
    p = root / path
    with open(p, "r+", encoding="utf-8") as f:
        s = f.read()
        if all(new in s for _, new in pairs):
            print("already", path)
            return
        for old, new in pairs:
            assert s.count(old) == 1, f"{path}: anchor not unique/missing: {old[:60]}"
            s = s.replace(old, new)
        f.seek(0)
        f.write(s)
        f.truncate()
    print("patched", path)


edit("living/living.js", [
    ('dpr: o.dpr || null, wxFeed: o.wxFeed || null };',
     'dpr: o.dpr || null, wxFeed: o.wxFeed || null, minWind: o.minWind || 0 };   // 12-19 relax: breeze floor'),
    ('const VAR = { sun: "sparkle", partly: "clouds", cloudy: "calm", rain: "rain", wind: "wind", breeze: "breeze", calm: "calm" };',
     'const VAR = { sun: "sparkle", partly: "clouds", cloudy: "calm", rain: "rain", wind: "wind", breeze: "breeze", calm: "calm" };\n'
     '    if (o.minWind) { VAR.calm = "breeze"; VAR.cloudy = "breeze"; }   // 12-19 relax: water never dead still'),
])
edit("living/living-sky.js", [
    ("sky.tw = mph != null ? Math.min(1, mph / 25) : t[0];",
     "sky.tw = Math.max(LV.minWind || 0, mph != null ? Math.min(1, mph / 25) : t[0]);   // 12-19 relax: breeze floor"),
])
if screen:
    edit("living-screen.js", [
        ('controls: null, dpr, wxFeed, time: q.get("time") })',
         'controls: null, dpr, wxFeed, time: q.get("time"), minWind: .35 })   // 12-19 Jason: always a light breeze'),
        ("if (PICK[1] != null) k.tw = Math.min(1, PICK[1] / 25);",
         "if (PICK[1] != null) k.tw = Math.max(.35, Math.min(1, PICK[1] / 25));"),
    ])
