"""bake.py - bake each Captain card's still parts into one WebP (2026-12-09, Jason: "hyper threaded py script").

Reads the cards from an HTML page (.cp-card-link: title, --cp-hue, data-shape/-damage/-vines/-tilt), asks Node to run
captain-gen.js (the same generator the page uses), then rasterises every still SVG with resvg (Rust) in a process pool,
one card per CPU core, and writes:
  baked/<key>.webp           the still picture, 1.5x (card 100 units = 192 css px -> 288 px), WebP q70
  captain-baked.js           window.CP_BAKED = {key: {img}}; captain3.js uses a baked picture when the key matches
A card whose options change gets a new key, so a stale picture is never shown (it just falls back to live drawing).
Run:  <venv python> bake.py captain3.html [--serial]     (--serial: one core, to compare times)
--pixel (12-09, Jason "What about pixel style"): bake at 1 px per 2 card units (card = 50 px wide), hard alpha,
32-colour palette, lossless WebP, into baked-pixel/ + captain-baked-pixel.js; the page shows it with
image-rendering: pixelated (square pixels, 4x on a 192 px card at 2x screens). Text stays sharp HTML.
12-09 later, Jason: "Let's make pixel default then": the style now comes from the page, not a flag.
<html data-cp-style> unset or "pixel" -> baked-pixel/ + captain-baked-pixel.js; "smooth" (the old default) ->
baked/ + captain-baked.js (same keys as before); "cel" -> baked-cel/ + captain-baked-cel.js. --pixel is ignored.
Needs: node, pip resvg-py + pillow."""
import io
import json
import os
import re
import subprocess
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from html import unescape
from pathlib import Path

import resvg_py
from PIL import Image

HERE = Path(__file__).parent
OUT = HERE / "baked"
SCALE = 2.88   # px per card unit: 100 units = 288 px = 1.5x of a 192 px card. 12-09: 2x at q86 made rust/moss
               # cards 125-150 KB (noise compresses badly); 1.5x q70 = ~39 KB average, still sharp on phones


def cards_from_html(path):
    """Card options from the page's .cp-card-link tags (title = first .cp-title text). Style: <html data-cp-style>
    for the page, data-style per card (12-09 cel option)."""
    src = path.read_text(encoding="utf-8")
    page_style = (re.search(r'<html[^>]*data-cp-style="(\w+)"', src) or [None, None])[1]
    out = []
    for m in re.finditer(r'<a class="cp-card-link[^"]*"([^>]*)>(.*?)</a>', src, re.S):
        attrs, body = m.group(1), m.group(2)
        a = dict(re.findall(r'data-(\w+)="([^"]*)"', attrs))
        hue = re.search(r"--cp-hue:\s*(-?[\d.]+)deg", attrs)
        title = re.search(r'<span class="cp-title">([^<]*)</span>', body)
        out.append({"title": unescape(title.group(1)) if title else "", "hue": float(hue.group(1)) if hue else 0,
                    "shape": a.get("shape"), "damage": a.get("damage"), "vines": a.get("vines"), "tilt": a.get("tilt"),
                    "style": a.get("style") or page_style})
    return out


def render(job):
    """One card: SVG -> PNG (resvg) -> WebP with alpha. Returns key, bytes, ms. job[3] = pixel style."""
    key, svg, w, pixel = job
    t = time.perf_counter()
    png = resvg_py.svg_to_bytes(svg_string=svg, width=w)
    buf = io.BytesIO()
    im = Image.open(io.BytesIO(bytes(png)))
    if pixel:   # hard alpha (no soft edges between pixels), 32 colours, lossless: flat runs compress to almost nothing
        im = im.convert("RGBA")
        a = im.getchannel("A").point(lambda v: 0 if v < 60 else (150 if v < 170 else 255))
        rgb = im.convert("RGB").quantize(colors=32, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE).convert("RGB")
        Image.merge("RGBA", (*rgb.split(), a)).save(buf, "WEBP", lossless=True, method=6)
    else:
        im.save(buf, "WEBP", quality=70, method=6, alpha_quality=80)
    return key, buf.getvalue(), (time.perf_counter() - t) * 1000


def main():
    page = HERE / sys.argv[1]
    serial = "--serial" in sys.argv
    opts = cards_from_html(page)
    gen = subprocess.run(["node", str(HERE / "bake-gen.js")], input=json.dumps(opts), capture_output=True,
                         text=True, check=True, cwd=HERE)
    specs = json.loads(gen.stdout)
    global OUT
    styles = {s["style"] for s in specs}
    pstyle = "cel" if "cel" in styles else "smooth" if styles == {"smooth"} else "pixel"
    OUT = HERE / {"pixel": "baked-pixel", "cel": "baked-cel", "smooth": "baked"}[pstyle]   # each style its own folder
    jobs = {s["key"]: (s["key"], s["still"], round((s["W"] + 2 * s["pad"]) * (0.5 if s["style"] == "pixel" else SCALE)),
                       s["style"] == "pixel") for s in specs}   # same card twice = once
    OUT.mkdir(exist_ok=True)
    t0 = time.perf_counter()
    if serial:
        results = [render(j) for j in jobs.values()]
    else:
        with ProcessPoolExecutor(max_workers=os.cpu_count()) as pool:
            results = list(pool.map(render, jobs.values()))
    wall = (time.perf_counter() - t0) * 1000
    manifest = {}
    for key, data, _ in results:
        (OUT / f"{key}.webp").write_bytes(data)
        manifest[key] = {"img": f"{OUT.name}/{key}.webp"}
    (HERE / {"pixel": "captain-baked-pixel.js", "cel": "captain-baked-cel.js", "smooth": "captain-baked.js"}[pstyle]).write_text(
        "/* captain-baked.js - written by bake.py, do not edit: which cards have a baked still picture. */\n"
        f"window.CP_BAKED = {json.dumps(manifest, indent=1)};\n", encoding="utf-8")
    size = sum(len(d) for _, d, _ in results)
    print(f"{len(opts)} cards, {len(jobs)} unique, {'1 core' if serial else f'{os.cpu_count()} cores'}: "
          f"{wall:.0f} ms wall, {sum(ms for *_, ms in results):.0f} ms of work, {size // 1024} KB WebP")


if __name__ == "__main__":
    main()
