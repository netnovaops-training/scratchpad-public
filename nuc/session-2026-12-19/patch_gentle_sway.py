# 12-19 Jason (phone shot, relax): "the background pulls the trees way too much ... fishtailed out of a mouth of a fishing
# line ... gentle sway ... move independently"; "fruit hangs from nothing"; "foreground tree branches sway - not doing that".
# 1 living-sky.js swayed(): strip tiles slide ~1/3 as far, slower, less gust surge; neighbouring crowns out of phase;
#   overhanging corner branches (top rows, near the frame edge) now sway from the edge instead of being held still.
# 2 living-shader.js photo warp: ~1/3 amplitude, slower phase, smaller gust surge.
# 3 hang add-on: far treeline fruit removed (stems dangled into the sky); items swing 2deg over 5-8 s (was 4deg / 3-5.5 s).
# Edits in place (inodes kept); backups ~/archive/2026-12-19/gentle-sway/.
import os, json, shutil
H = os.path.expanduser("~"); ARC = H + "/archive/2026-12-19/gentle-sway/"; os.makedirs(ARC, exist_ok=True)
APP = "/mnt/vault/media/screensaver/app/"; WALL = H + "/nuc-homelab/web/public/wall/"; WC = H + "/afk-wt-1218/"
LIV = [APP + "living/", WALL + "living/", WC + "living/", WALL + "ivy-beta/app/living/"]
def patch(p, pairs, tag):
    if not os.path.exists(p): print("missing", p); return
    s = open(p, encoding="utf-8").read(); o = s
    for a, b in pairs:
        if b in s: continue
        if a.startswith('float amp=') and s.count(a) == 0: continue   # two shader variants (live 3W^2, beta 8W^2)
        assert s.count(a) == 1, (p, a[:70], s.count(a)); s = s.replace(a, b)
    if s == o: print("same", p); return
    shutil.copy2(p, ARC + tag)
    with open(p, "r+", encoding="utf-8", newline="\n") as f: f.write(s); f.truncate()
    print("ok", p)
SKY = [
 ("const W = sky.wind, base = (TUNE.sway ?? 1) * (1.6 + 5.5 * W + 8 * W * W), t = img._tiles;",
  "const W = sky.wind, base = (TUNE.sway ?? 1) * (.8 + 1.6 * W + 2.5 * W * W), t = img._tiles;   // 12-19 Jason: gentle (was 1.6 + 5.5W + 8W^2: crowns sheared like a reeled line)"),
 ("const f = yc < ct ? 2.2 * yc / ct : yc < bt0 ? 1.6 + .6 * (bt0 - yc) / 60 : 1.6;",
  "const ed = Math.min(x + TW / 2, sw - x - TW / 2), hang = yc < ct * .75 ? Math.min(1.3, ed / 420) : 0;   // 12-19: overhanging corner branches sway from the frame edge\n      const f = yc < ct ? Math.max(2.2 * yc / ct, hang) : yc < bt0 ? 1.6 + .6 * (bt0 - yc) / 60 : 1.6;"),
 ("const ph = T * (1.1 + 1.6 * W) + xu * 2, fl = T * (3 + 4 * W) + xu * 3;",
  "const ph = T * (.6 + .9 * W) + xu * 7, fl = T * (1.7 + 2 * W) + xu * 11;   // 12-19: slower, and each crown on its own phase"),
 ("const ef = Math.min(1, Math.min(x + TW / 2, sw - x - TW / 2) / 320);", "const ef = Math.min(1, ed / 90);"),
 ("const dx = Math.round(base * (1 + 1.4 * gust) * f * ef * (Math.sin(ph) * .75 + Math.sin(fl) * .2));",
  "const dx = Math.round(base * (1 + .45 * gust) * f * ef * (Math.sin(ph) * .8 + Math.sin(fl) * .12));"),
]
SH = [
 ("float amp=SWAY*(1.6+5.5*WIND+3.*WIND*WIND)*mix(1.,.6,WIND*WIND)*", "float amp=SWAY*(.8+1.9*WIND+1.2*WIND*WIND)*mix(1.,.7,WIND*WIND)*"),
 ("float amp=SWAY*(1.6+5.5*WIND+8.*WIND*WIND)*mix(1.,.6,WIND*WIND)*", "float amp=SWAY*(.8+1.9*WIND+1.2*WIND*WIND)*mix(1.,.7,WIND*WIND)*"),
 ("*(1.+1.4*min(gust,.6))/1536.;", "*(1.+.45*min(gust,.6))/1536.;   // 12-19 Jason: gentle, no tugging (was 1.6+5.5W+3W^2, gust x1.84)"),
 ("float ph=T*(1.1+1.6*WIND)+", "float ph=T*(.6+.9*WIND)+"),
 ("fl=T*(3.+4.*WIND)+n(p*vec2(70.,50.))*6.28;", "fl=T*(1.8+2.2*WIND)+n(p*vec2(70.,50.))*6.28;"),
]
for i, d in enumerate(LIV):
    patch(d + "living-sky.js", SKY, f"living-sky.js.{i}")
    patch(d + "living-shader.js", SH, f"living-shader.js.{i}")
HANG = [APP + "living/addons/hang/", WALL + "living/addons/hang/", WALL + "ivy-beta/app/addons/hang/"]
for i, d in enumerate(HANG):
    p = d + "addon.json"
    if os.path.exists(p):
        c = json.load(open(p))
        if "far" in c:
            shutil.copy2(p, ARC + f"addon.json.{i}"); c["far_off_1219"] = c.pop("far")
            c["note_far"] = "12-19 Jason: far treeline fruit hung from nothing (stems into the sky) - off; items only on branch tips"
            with open(p, "r+") as f: f.write(json.dumps(c, indent=1)); f.truncate(); print("far off", p)
    patch(d + "addon.js", [
      ('s2.setProperty("--sw", (it.sw ?? 4) + "deg"); s2.setProperty("--t", 3 + Math.random() * 2.5 + "s");',
       's2.setProperty("--sw", Math.min(2, it.sw ?? 2) + "deg"); s2.setProperty("--t", 5 + Math.random() * 3 + "s");   // 12-19 Jason: gentle')],
      f"addon.js.{i}")
