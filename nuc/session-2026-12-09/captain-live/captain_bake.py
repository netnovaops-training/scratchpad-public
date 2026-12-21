#!/home/user/venvs/captain/bin/python
"""captain_bake.py - bake the Captain monitor pictures for /home (2026-12-09, Jason: "Make it live", bake = NUC venv).

Reads every app card title from wall/me/*.json (all people), asks Node to run wall/captain/captain-gen.js (the same
file the page loads) for the pixel style, and renders each card whose key has no picture yet:
SVG -> PNG (resvg, Rust) -> hard alpha, 32 colours -> lossless WebP into wall/captain/baked-pixel/<key>.webp.
Then writes wall/captain/captain-baked.js (window.CP_BAKED = {key: {img}}) through a temp file + rename, and only
when it changed. Nothing new = nothing written (cron every 10 min costs one Node run).
A card with no picture yet still works: captain3.js draws it in the browser (canvas, same look).
Venv: ~/venvs/captain (python3 -m venv --without-pip; pip, pillow, resvg-py installed from wheels downloaded on
the PC: the NUC has no python3-venv / pip and no sudo here).
Run: ~/nuc-homelab/bin/captain_bake.py [--dry]   (--dry: say what would be baked, write nothing)
"""
import io
import json
import os
import subprocess
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import resvg_py
from PIL import Image

WALL = Path.home() / "nuc-homelab/web/public/wall"
CAP = WALL / "captain"
OUT = CAP / "baked-pixel"
MANIFEST = CAP / "captain-baked.js"
GEN_JS = Path(__file__).with_name("captain_bake_gen.js")


def titles():
    """Every app card title in every person's card file (a broken file is skipped, the rest still bake)."""
    out = set()
    for f in sorted((WALL / "me").glob("*.json")):
        try:
            cards = json.loads(f.read_text(encoding="utf-8")).get("cards") or []
        except (OSError, ValueError) as e:
            print(f"skip {f.name}: {e}", file=sys.stderr)
            continue
        out.update(c["title"] for c in cards if c.get("kind") == "app" and isinstance(c.get("title"), str))
    return sorted(out)


def render(job):
    """One card: SVG -> PNG at 1 px per 2 units -> pixel WebP bytes (same steps as the scratchpad bake.py --pixel)."""
    key, svg, w = job
    png = resvg_py.svg_to_bytes(svg_string=svg, width=w)
    im = Image.open(io.BytesIO(bytes(png))).convert("RGBA")
    a = im.getchannel("A").point(lambda v: 0 if v < 60 else (150 if v < 170 else 255))
    rgb = im.convert("RGB").quantize(colors=32, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE).convert("RGB")
    buf = io.BytesIO()
    Image.merge("RGBA", (*rgb.split(), a)).save(buf, "WEBP", lossless=True, method=6)
    return key, buf.getvalue()


def main():
    dry = "--dry" in sys.argv
    t0 = time.perf_counter()
    names = titles()
    gen = subprocess.run(["node", str(GEN_JS), str(CAP / "captain-gen.js")], input=json.dumps([{"title": t} for t in names]),
                         capture_output=True, text=True, check=True, timeout=60)
    specs = json.loads(gen.stdout)
    todo = {s["key"]: (s["key"], s["still"], round((s["W"] + 2 * s["pad"]) * 0.5)) for s in specs
            if not (OUT / f"{s['key']}.webp").exists()}
    if dry:
        print(f"{len(names)} titles, {len(todo)} to bake: " + ", ".join(s["title"] for s in specs if s["key"] in todo))
        return
    OUT.mkdir(parents=True, exist_ok=True)
    if todo:
        with ProcessPoolExecutor(max_workers=min(4, os.cpu_count() or 1)) as pool:
            for key, data in pool.map(render, todo.values()):
                tmp = OUT / f".{key}.webp.tmp"
                tmp.write_bytes(data)
                tmp.replace(OUT / f"{key}.webp")
    manifest = {s["key"]: {"img": f"captain/baked-pixel/{s['key']}.webp"} for s in specs if (OUT / f"{s['key']}.webp").exists()}
    text = ("/* captain-baked.js - written by ~/nuc-homelab/bin/captain_bake.py, do not edit: the baked Captain pictures. */\n"
            f"window.CP_BAKED = {json.dumps(manifest, indent=1, sort_keys=True)};\n")
    old = MANIFEST.read_text(encoding="utf-8") if MANIFEST.exists() else ""
    if text != old:
        tmp = CAP / ".captain-baked.js.tmp"
        tmp.write_text(text, encoding="utf-8")
        tmp.replace(MANIFEST)
    if todo or text != old:
        print(f"{time.strftime('%F %T')} {len(names)} titles, baked {len(todo)}, manifest {'updated' if text != old else 'same'}, "
              f"{(time.perf_counter() - t0) * 1000:.0f} ms")


if __name__ == "__main__":
    main()
