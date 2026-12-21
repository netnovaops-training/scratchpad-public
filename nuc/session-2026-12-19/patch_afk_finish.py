# Finish AFK 12-18: picked weather fades in place (LivingPick) on live relax; scope the season tint to .tint.season
# (live relax, /home wall, ivy beta). In-place writes keep inodes; backups go to ~/archive/2026-12-19/afk-finish/.
import os, shutil
H = os.path.expanduser("~"); ARC = H + "/archive/2026-12-19/afk-finish/"; os.makedirs(ARC, exist_ok=True)
APP = "/mnt/vault/media/screensaver/app/"; WALL = H + "/nuc-homelab/web/public/wall/"
def patch(p, pairs, tag):
    s = open(p, encoding="utf-8").read(); o = s
    for a, b in pairs:
        if b in s and a not in s: continue
        assert s.count(a) == 1, (p, a[:50], s.count(a)); s = s.replace(a, b)
    if s == o: print("same", p); return
    shutil.copy2(p, ARC + tag)
    with open(p, "r+", encoding="utf-8", newline="\n") as f: f.write(s); f.truncate()
    print("ok", p)
patch(APP + "living-screen.js", [
    ('const PICK = { clear:', 'const PICKS = { clear:'),
    ('hurricane: ["thunderstorm", 70, "rain"] }[q.get("wx")];', 'hurricane: ["thunderstorm", 70, "rain"] }, PICK = PICKS[q.get("wx")];'),
    ('if (k && k.pinTime && q.get("time")) k.pinTime(q.get("time")); })',
     'if (k && k.pinTime && q.get("time")) k.pinTime(q.get("time"));\n'
     '      // 12-18: the screensaver changes the picked weather in place, so the new weather fades in (no reload)\n'
     '      window.LivingPick = (wx) => { const P = PICKS[wx]; if (!P || !k) return false;\n'
     '        k.setWeather(P[0], P[1], 40); return true; }; })')], "living-screen.js")
SEL = ".season { -webkit-mask: var(--foliage)"
for i, p in enumerate([APP + "living/living.css", WALL + "living/living.css", WALL + "ivy-beta/app/living/living.css"]):
    s = open(p, encoding="utf-8").read()
    if "\n.tint.season {" in s: print("already", p); continue
    patch(p, [("\n" + SEL, "\n.tint" + SEL)], f"living.css.{i}")
