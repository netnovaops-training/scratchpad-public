"""garden_live_index.py - Garden Live 7/7 (12-17): build manifest.json + index.html for ai-art/web/garden-live/.
Each scene folder <scene>/ holds scene.json (hand-written: size, tile places, moments), base.webp, winter.webp,
foliage.png, dips.json and the H.264 clips <tile>-<variant>-s<seed>.mp4 (patch already blended at its edges).
The builder groups clips per variant and seed (one seed = one set of tiles that play together) so the player can
pick a different variety each time. Moments list their layer PNG and clip files in scene.json.
Run on the NUC after new clips: python3 garden_live_index.py [DIR]   (default /mnt/vault/media/ai-art/web/garden-live)
Outcome: written 2026-12-17; first build pending.
"""
import json, pathlib, re, sys

d = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else "/mnt/vault/media/ai-art/web/garden-live")
CLIP = re.compile(r"^([A-Z])-([a-z]+)-s(\d+)\.mp4$")
scenes = []
for sj in sorted(d.glob("*/scene.json")):
    sd, cfg = sj.parent, json.loads(sj.read_text())
    sets = {}
    for f in sorted(sd.glob("*.mp4")):
        m = CLIP.match(f.name)
        if not m or m.group(1) not in cfg["place"]:
            continue
        x, y, w, h = cfg["place"][m.group(1)]
        sets.setdefault(m.group(2), {}).setdefault(m.group(3), []).append(
            {"src": f"{sd.name}/{f.name}", "x": x, "y": y, "w": w, "h": h})
    moments = []
    for mo in cfg.get("moments", []):
        clips = [{"src": f"{sd.name}/{c['file']}", "x": c["x"], "y": c["y"], "w": c["w"], "h": c["h"]}
                 for c in mo.get("clips", []) if (sd / c["file"]).exists()]
        layer = f"{sd.name}/{mo['layer']}" if mo.get("layer") and (sd / mo["layer"]).exists() else None
        if layer or clips:
            moments.append({"id": mo["id"], "label": mo["label"], "last": mo.get("last", False),
                            "hold": mo.get("hold", 3000), "layer": layer, "clips": clips,
                            "rise": mo.get("rise", False), "ring": mo.get("ring")})
    scenes.append({"id": sd.name, "w": cfg["w"], "h": cfg["h"], "base": f"{sd.name}/base.webp",
                   "winter": f"{sd.name}/winter.webp" if (sd / "winter.webp").exists() else None,
                   "foliage": f"{sd.name}/foliage.png",
                   "water": f"{sd.name}/water.png" if (sd / "water.png").exists() else None,   # 12-17 sky.js ripples
                   "skypack": f"{sd.name}/skypack.png" if (sd / "skypack.png").exists() else None,   # sky / far / depth
                   "horizon": cfg.get("horizon", 0.1),
                   "blossom": cfg.get("blossom"),   # magnolia / cherry petals in spring (live.js)
                   "dips": json.loads((sd / "dips.json").read_text()) if (sd / "dips.json").exists() else [],
                   "variants": {v: list(s.values()) for v, s in sets.items()}, "moments": moments})
(d / "manifest.json").write_text(json.dumps({"scenes": scenes}, indent=1))

B = lambda k, vals: "".join(f'<button type="button" data-k="{k}" data-v="{v}">{t}</button>' for v, t in vals)
moments = scenes[0]["moments"] if scenes else []
(d / "index.html").write_text(f"""<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><meta name="robots" content="noindex">
<title>Garden Live preview</title><link rel="stylesheet" href="live.css">
<body data-season="summer" data-weather="sun">
<header><h1>Garden Live: {scenes[0]['id'] if scenes else ''}</h1>
<fieldset><legend>Season</legend>{B("season", [("spring", "Spring"), ("summer", "Summer"), ("autumn", "Autumn"), ("winter", "Winter")])}</fieldset>
<fieldset><legend>Time</legend>{B("time", [("morning", "Morning"), ("day", "Day"), ("evening", "Evening"), ("night", "Night")])}</fieldset>
<fieldset><legend>Weather</legend>{B("weather", [("sun", "Sunny"), ("partly", "Partly cloudy"), ("cloudy", "Cloudy"), ("calm", "Calm"), ("breeze", "Breeze"), ("wind", "Windy"), ("rain", "Rain"), ("snow", "Snow")])}</fieldset>
<fieldset><legend>Scene</legend>{"".join(f'<a class="scn" href="?scene={x["id"]}">{x["id"].replace("-", " ").title()}</a>' for x in scenes)}</fieldset>
<fieldset><legend>Sound</legend><button type="button" id="sound" aria-pressed="false">Sound off</button></fieldset>
<fieldset><legend>Sky</legend><button type="button" data-sky="live">Live weather</button><button type="button" data-sky="ff">Fast-forward a rain day</button></fieldset>
<fieldset><legend>Play now</legend>{B("moment", [(m["id"], m["label"]) for m in moments])}</fieldset>
<a href="../">All AI art</a></header>
<div class="stage"><img class="base" alt="Ivy pond garden"><canvas class="glb" aria-hidden="true"></canvas><div class="tint season"></div><div class="tint time"></div>
<div class="tint weather"></div><canvas class="gll" aria-hidden="true"></canvas><canvas class="fx"></canvas></div>
<p class="note"><strong id="prog"></strong><br><span id="sky"></span><br><span id="now" aria-live="polite"></span> Moments (frogs, turtle, ivy) come every 30-90 s; the alligator closes each round.
Video: H.264 MP4 (plays on every browser).</p>
<section class="progress" aria-labelledby="ph"><h2 id="ph">Progress: every clip, done or coming</h2>
<div class="pmap" id="pmap"></div><p class="pnow" id="pnow" aria-live="polite">Map: tap a green part to play it in place. Letters match the list.</p><ul id="plist"></ul></section>
<script src="live.js" defer></script><script src="skyclouds.js" defer></script><script src="sky.js" defer></script><script src="garden-sound.js" defer></script></body></html>""")
print("Outcome:", len(scenes), "scene(s),", sum(len(s["variants"]) for s in scenes), "variant(s),",
      sum(len(s["moments"]) for s in scenes), "moment(s)")
