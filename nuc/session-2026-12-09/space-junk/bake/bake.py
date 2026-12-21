"""Bake the /home space-junk pixel art into small WebP files (2026-12-09).

Jason: "Can my GPU make these so they are pre-rendered ... a variety, not big". Answer chosen: bake from the current
art (no GPU needed; it is a few thousand coloured cells). How: serve the local copy of the wall page, inject
junk-gen.js, build each piece with its own seed, read every cell's computed fill (so theme colour tokens resolve to
real colours through a 1x1 canvas), and paint the cells with Pillow at 1 px per cell, alpha-composited in draw order. Output:
<out>/<kind>-<n>.webp (lossless) + manifest.json {kind: count}. The page scales them up with image-rendering: pixelated.
Usage: python bake.py <site dir> <out dir>
"""
import json, subprocess, sys, time
from pathlib import Path
from PIL import Image
from playwright.sync_api import sync_playwright

KINDS = {   # kind: (count, JS call building one piece from rng r)
    "rock": (16, "G.pixelRock(r)"), "sat": (4, "G.satellite(r)"),
    "lava": (8, "G.pixelPlanet(r, 'lava')"), "ice": (8, "G.pixelPlanet(r, 'ice')"), "gas": (8, "G.pixelPlanet(r, 'gas')"),
    "sea": (8, "G.pixelPlanet(r, 'sea')"), "x": (8, "G.xPlanet(r)"), "giant": (8, "G.blockGiant(r)"),
    "city": (8, "G.cubeCity(r)"), "hole": (6, "G.blackHole(r)"),
    # suns: 3 of each type, numbered in this order: yellow 0-2, orange 3-5, red 6-8, blue 9-11, white 12-14
    "sun": (15, "G.sun(r, ['yellow', 'orange', 'red', 'blue', 'white'][Math.floor(i / 3)])"),
}
# Jason: "Maybe diff colors too, for some". Extra recoloured copies of the first 4 variants of these kinds, hue turned
# by these degrees (alpha kept): blue/violet lava, mint/pink ice, teal/violet gas, alien seas, teal/gold X, sandstone
# giant, green-glass city, blue-hot black hole. Rocks and satellites keep their colours.
HUES = {"lava": [180, 250], "ice": [120, 290], "gas": [150, 250], "sea": [90, 200], "x": [150, 60],
        "giant": [40], "city": [110], "hole": [190]}

def turn(img, deg):
    a = img.getchannel("A"); h, s_, v = img.convert("RGB").convert("HSV").split()
    h = h.point(lambda x: (x + round(deg / 360 * 256)) % 256)
    out = Image.merge("HSV", (h, s_, v)).convert("RGBA"); out.putalpha(a); return out

site, out = Path(sys.argv[1]), Path(sys.argv[2]); out.mkdir(parents=True, exist_ok=True)
gen = Path(__file__).with_name("junk-gen.js").read_text(encoding="utf-8")

def colour(v):   # [r, g, b, a] 0-255 from the page's canvas (computed fills can be oklab()/color-mix, canvas resolves all)
    return tuple(v) if v[3] else None

srv = subprocess.Popen([sys.executable, "-m", "http.server", "8951", "--bind", "127.0.0.1", "-d", str(site)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
time.sleep(1.5)
try:
    with sync_playwright() as p:
        b = p.chromium.launch(); pg = b.new_page(color_scheme="dark")
        pg.goto("http://127.0.0.1:8951/index.html"); pg.wait_for_timeout(2500)
        pg.add_script_tag(content=gen)
        manifest, total = {}, 0
        for ki, (kind, (count, call)) in enumerate(KINDS.items()):
            for i in range(count):
                cells = pg.evaluate(f"""() => {{ const G = window.JunkGen, i = {i}, r = G.rng({(ki + 1) * 7919 + i * 104729});
                  const svg = {call}; document.body.append(svg);
                  const [, , w, h] = svg.getAttribute('viewBox').split(' ').map(Number);
                  const cx = document.createElement('canvas').getContext('2d', {{willReadFrequently: true}});
                  const rgba = (f) => {{ cx.clearRect(0, 0, 1, 1); cx.fillStyle = f; cx.fillRect(0, 0, 1, 1); return [...cx.getImageData(0, 0, 1, 1).data]; }};
                  const c = [...svg.querySelectorAll('rect')].map(q => [+q.getAttribute('x'), +q.getAttribute('y'), rgba(getComputedStyle(q).fill)]);
                  svg.remove(); return {{w, h, c}}; }}""")
                img = Image.new("RGBA", (cells["w"], cells["h"]), (0, 0, 0, 0))
                for x, y, f in cells["c"]:
                    col = colour(f)
                    if col is None: continue
                    px = Image.new("RGBA", (1, 1), col); img.alpha_composite(px, (int(x), int(y)))
                path = out / f"{kind}-{i}.webp"; img.save(path, "WEBP", lossless=True); total += path.stat().st_size
            n = count
            for deg in HUES.get(kind, []):
                for i in range(4):
                    turn(Image.open(out / f"{kind}-{i}.webp"), deg).save(out / f"{kind}-{n}.webp", "WEBP", lossless=True)
                    total += (out / f"{kind}-{n}.webp").stat().st_size; n += 1
            manifest[kind] = n
        (out / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
        print("baked", sum(manifest.values()), "files,", total, "bytes")
        b.close()
finally:
    srv.terminate()
