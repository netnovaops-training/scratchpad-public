"""living_index.py - Living Scenes: build manifest.json + a preview index.html for one scene pack (12-17; generalised
from garden_live_index.py so every pack / theme gets the same page and the work is done once).

A pack folder holds the engine (living/) and one folder per scene. Each scene folder <scene>/ holds:
  scene.json (w, h, place {tile: [x, y, w, h]}, moments, horizon, water_top, blossom, tags, alt, optional sounds),
  base.webp, winter.webp, foliage.png, water.png, skypack.png, dips.json, clips <tile>-<variant>-s<seed>.mp4.
Clips are grouped per variant and seed (one seed = one set of tiles that play together) so the player picks a
different set each time. Nothing about a single scene lives in code: everything comes from these files.

Run on the NUC after new clips / scenes:
  python3 living_index.py DIR [--title "Garden Live"] [--engine living/] [--back ../]
Outcome: written 2026-12-17; the garden-live page built by it matched the old page in the Playwright checks.
"""
import argparse, html, json, pathlib, re

CLIP = re.compile(r"^([A-Z])-([a-z]+)-s(\d+)\.mp4$")


def opt(sd, name):
    """Return '<scene>/<name>' if that file exists in the scene folder, else None."""
    return f"{sd.name}/{name}" if (sd / name).exists() else None


def scene_entry(sd, cfg):
    """Build one manifest entry from a scene folder and its scene.json."""
    sets = {}
    for f in sorted(sd.glob("*.mp4")):
        m = CLIP.match(f.name)
        if not m or m.group(1) not in cfg.get("place", {}):
            continue
        x, y, w, h = cfg["place"][m.group(1)]
        sets.setdefault(m.group(2), {}).setdefault(m.group(3), []).append(
            {"src": f"{sd.name}/{f.name}", "x": x, "y": y, "w": w, "h": h})
    moments = []
    for mo in cfg.get("moments", []):
        clips = [{"src": f"{sd.name}/{c['file']}", "x": c["x"], "y": c["y"], "w": c["w"], "h": c["h"]}
                 for c in mo.get("clips", []) if (sd / c["file"]).exists()]
        layer = opt(sd, mo["layer"]) if mo.get("layer") else None
        if layer or clips or mo.get("story"):
            moments.append({"id": mo["id"], "label": mo["label"], "last": mo.get("last", False),
                            "hold": mo.get("hold", 3000), "layer": layer, "clips": clips,
                            "rise": mo.get("rise", False), "ring": mo.get("ring"), "swim": mo.get("swim"),
                            "story": mo.get("story")})
    return {"id": sd.name, "w": cfg["w"], "h": cfg["h"], "base": f"{sd.name}/base.webp",
            "alt": cfg.get("alt", sd.name.replace("-", " ")),
            "winter": opt(sd, "winter.webp"), "foliage": f"{sd.name}/foliage.png",
            # 12-18 tree variants: base-<season>[-a|-b].webp; the page shows one per day (living.js setBase)
            "seasons": {k: [f"{sd.name}/{f.name}" for f in sorted(sd.glob(f"base-{k}*.webp"))]
                        for k in ("spring", "summer", "autumn") if any(sd.glob(f"base-{k}*.webp"))},
            "water": opt(sd, "water.png"), "skypack": opt(sd, "skypack.png"),
            "horizon": cfg.get("horizon", 0.1), "water_top": cfg.get("water_top", 0.265),
            "blossom": cfg.get("blossom"), "tags": cfg.get("tags", []),
            "sounds": opt(sd, "sounds.json"),
            # story actors (living-story.js): only files that exist; a missing face is simply never shown
            "actors": {k: {"src": opt(sd, v["src"]), "reflect": v.get("reflect", False), "faces": {f: opt(sd, x) for f, x in v.get("faces", {}).items() if opt(sd, x)},
                           **{x: v[x] for x in ("pivot", "blend", "top") if x in v}}
                       for k, v in cfg.get("actors", {}).items() if opt(sd, v["src"])},
            "dips": json.loads((sd / "dips.json").read_text()) if (sd / "dips.json").exists() else [],
            "residents": cfg.get("residents", []),
            "variants": {v: list(s.values()) for v, s in sets.items()}, "moments": moments}


def page(scenes, title, engine, back):
    """Preview page: controls + stage (built by living.js) + progress map."""
    B = lambda k, vals: "".join(f'<button type="button" data-k="{k}" data-v="{v}">{t}</button>' for v, t in vals)
    moments = sorted({(m["id"], m["label"]) for s in scenes for m in s["moments"]})
    links = "".join(f'<a class="scn" href="?scene={s["id"]}">{html.escape(s["id"].replace("-", " ").title())}</a>' for s in scenes)
    t = html.escape(title)
    return f"""<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><meta name="robots" content="noindex">
<meta name="theme-color" content="#0f1d1b">
<title>{t} preview</title><link rel="stylesheet" href="{engine}living.css"><link rel="stylesheet" href="preview.css">
<body data-season="summer" data-weather="sun">
<figure class="hero"><div class="stage"></div>
<figcaption><h1 id="scene-name">{t}</h1><p id="sky"></p><p id="now" aria-live="polite"></p></figcaption></figure>
<section class="controls" aria-label="Scene controls">
<fieldset><legend>Scene</legend>{links}</fieldset>
<fieldset><legend>Season</legend>{B("season", [("spring", "Spring"), ("summer", "Summer"), ("autumn", "Autumn"), ("winter", "Winter")])}</fieldset>
<fieldset><legend>Time</legend>{B("time", [("morning", "Morning"), ("day", "Day"), ("evening", "Evening"), ("night", "Night")])}</fieldset>
<fieldset><legend>Weather</legend>{B("weather", [("sun", "Sunny"), ("partly", "Partly cloudy"), ("cloudy", "Cloudy"), ("calm", "Calm"), ("breeze", "Breeze"), ("wind", "Windy"), ("rain", "Rain"), ("snow", "Snow")])}</fieldset>
<fieldset><legend>Sky</legend><button type="button" data-sky="live">Live weather</button><button type="button" data-sky="ff">Fast-forward a rain day</button></fieldset>
<fieldset><legend>Sound</legend><button type="button" id="sound" aria-pressed="false">Sound off</button></fieldset>
<fieldset><legend>Play now</legend>{B("moment", moments)}</fieldset>
<a class="back" href="{back}">All AI art</a></section>
<p class="note"><strong id="prog"></strong> Wildlife moments come every 30-90 seconds.</p>
<section class="progress" aria-labelledby="ph"><h2 id="ph">Progress: every clip, done or coming</h2>
<div class="pmap" id="pmap"></div><p class="pnow" id="pnow" aria-live="polite">Map: tap a green part to play it in place. Letters match the list.</p><ul id="plist"></ul></section>
<script src="{engine}living.js" data-mount="body" data-manifest="manifest.json" data-controls=".controls" defer></script>
<script src="{engine}living-clouds.js" defer></script><script src="{engine}living-shader.js" defer></script><script src="{engine}living-sky.js" defer></script>
<script src="{engine}living-sound.js" defer></script><script src="{engine}living-story.js" defer></script>
<script src="{engine}living-map.js" defer></script></body></html>"""


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("dir", nargs="?", default="/mnt/vault/media/ai-art/web/garden-live")
    ap.add_argument("--title", default="Garden Live")
    ap.add_argument("--engine", default="living/")
    ap.add_argument("--back", default="../")
    a = ap.parse_args()
    d = pathlib.Path(a.dir)
    scenes = [scene_entry(sj.parent, json.loads(sj.read_text())) for sj in sorted(d.glob("*/scene.json"))]
    (d / "manifest.json").write_text(json.dumps({"scenes": scenes}, indent=1))
    (d / "index.html").write_text(page(scenes, a.title, a.engine, a.back))
    print("Outcome:", len(scenes), "scene(s),", sum(len(s["variants"]) for s in scenes), "variant(s),",
          sum(len(s["moments"]) for s in scenes), "moment(s)")


if __name__ == "__main__":
    main()
