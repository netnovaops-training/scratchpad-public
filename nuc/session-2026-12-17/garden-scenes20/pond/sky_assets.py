"""sky_assets.py - Garden Live sky layers (12-17, Jason: clouds "from distances ... chug along at slow smooth speeds
where there is an obvious sky", "pass behind items like trees and buildings and in front of mountains", the current
moon with its phase, a sun burst at sunrise / sunset).

Runs inside ai-stack/animate-pilot (transformers 4.57, diffusers 0.39) on the GPU:
  python sky_assets.py depth /scenes /work/depth
      Depth Anything V2 Small (Apache-2.0, depth-anything/Depth-Anything-V2-Small-hf) on every *-summer.webp.
      Writes per scene: <name>-depth.png (8-bit, near = bright), <name>-sky.png (white + alpha: far pixels connected
      to the top edge = open sky), <name>-far.png (white + alpha: distant hills / mountains / far tree line, the band
      just nearer than the sky; clouds and sky colour may sit IN FRONT of this) and a contact sheet depth-sheet.png.
      Sky share per scene is printed, so scenes with no real sky get no clouds.
  python sky_assets.py clouds /work/clouds
      RealVisXL v5 (same model as the scenes) paints cloud photos on a plain sky, then each is keyed off its sky
      colour (border median) into a WebP with alpha: colour un-mixed from the sky so edges keep no blue fringe.
      Types x distances listed in CLOUDS; also a real-looking moon disc for the sky (phase is drawn by the page).
Outcome: written 2026-12-17; first run queued by run_sky.sh after the frog / gator / snow paintings.
"""
import json, os, sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

mode = sys.argv[1]

if mode == "depth":
    import torch
    from transformers import pipeline
    src, dst = Path(sys.argv[2]), Path(sys.argv[3]); dst.mkdir(parents=True, exist_ok=True)
    pipe = pipeline("depth-estimation", model="depth-anything/Depth-Anything-V2-Small-hf", device=int(os.environ.get("DEVICE", 0)))   # 12-17: -1 = CPU (small model, ~1-3 s each)
    stats, tiles = {}, []
    for f in sorted(src.glob("*-summer.webp")):
        name = f.stem.replace("-summer", "")
        img = Image.open(f).convert("RGB")
        d = pipe(img)["predicted_depth"].squeeze().float().cpu().numpy()     # relative inverse depth: big = near
        d = np.array(Image.fromarray(d).resize(img.size, Image.BILINEAR))
        lo, hi = np.percentile(d, 1), np.percentile(d, 99.5)
        n = np.clip((d - lo) / (hi - lo + 1e-6), 0, 1)
        Image.fromarray((n * 255).astype(np.uint8)).save(dst / f"{name}-depth.png")
        # sky: the farthest pixels that touch the top edge (flood fill from the top row through "far" pixels)
        far0 = (n < 0.035).astype(np.uint8) * 255
        m = Image.fromarray(far0)
        for x in range(0, img.width, 16):
            if far0[0, x]:
                ImageDraw.floodfill(m, (x, 0), 128)
        sky = (np.array(m) == 128)
        # far band: next depth slice below the sky line (hills, mountains, the far tree line)
        far = (n >= 0.035) & (n < 0.16) & ~sky
        rows = np.where(sky.any(1))[0]
        if len(rows):
            far &= (np.arange(img.height)[:, None] < rows.max() + img.height * 0.12)
        else:
            far[:] = False
        for nm, mk in (("sky", sky), ("far", far)):
            a = Image.fromarray((mk * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(1.5))
            o = Image.new("RGBA", img.size, (255, 255, 255, 0)); o.putalpha(a); o.save(dst / f"{name}-{nm}.png", optimize=True)
        stats[name] = {"sky": round(float(sky.mean()), 3), "far": round(float(far.mean()), 3),
                       "sky_bottom": round(float(rows.max() / img.height), 3) if len(rows) else 0}
        print(name, stats[name], flush=True)
        # sheet row: picture | depth | sky (blue) + far (orange) over the picture
        t = img.resize((384, 208))
        dd = Image.fromarray((n * 255).astype(np.uint8)).convert("RGB").resize((384, 208))
        ov = np.array(img, dtype=np.float32); ov[sky] = ov[sky] * .4 + np.array([60, 140, 255]) * .6
        ov[far] = ov[far] * .4 + np.array([255, 150, 40]) * .6
        tiles.append((name, t, dd, Image.fromarray(ov.astype(np.uint8)).resize((384, 208))))
    (dst / "sky-stats.json").write_text(json.dumps(stats, indent=1))
    sheet = Image.new("RGB", (384 * 3, 208 * len(tiles)), "black")
    for i, (_, a, b, c) in enumerate(tiles):
        for j, im in enumerate((a, b, c)): sheet.paste(im, (384 * j, 208 * i))
    sheet.save(dst / "depth-sheet.png")
    print("Outcome: depth for", len(tiles), "scenes ->", dst)

elif mode == "clouds":
    import torch
    from diffusers import StableDiffusionXLPipeline
    dst = Path(sys.argv[2]); dst.mkdir(parents=True, exist_ok=True)
    P = "realistic photo, no ground, no trees, no birds, nothing but sky"
    CLOUDS = [   # name, prompt, seeds  (near = big and close, mid = several smaller, far = low flat row on the horizon)
        ("cumulus-near", f"one large fluffy white cumulus cloud filling the middle of a clear deep blue sky, {P}", [1, 2]),
        ("cumulus-mid", f"three small white fair-weather cumulus clouds spaced apart in a clear deep blue sky, {P}", [1, 2]),
        ("cumulus-far", f"a thin row of tiny distant white clouds low along the bottom of a clear deep blue sky, {P}", [1]),
        ("cirrus", f"high thin wispy white cirrus cloud streaks across a clear deep blue sky, {P}", [1, 2]),
        ("stratocumulus", f"a patchy grey-white layer of stratocumulus clouds with gaps, against pale blue sky, {P}", [1]),
        ("rain", f"one heavy dark grey rain cloud with soft ragged edges against a pale grey-white sky, {P}", [1, 2]),
        ("sunset", f"one fluffy cumulus cloud lit orange and pink by the setting sun, clear deep blue twilight sky, {P}", [1, 2]),
        ("moonlit", f"one soft cloud with silver moonlit edges against a dark navy night sky, {P}", [1]),
        ("moon", "the full moon, sharp detailed craters and maria, centred, on a pure black background, astronomy photo", [1]),
    ]
    pipe = StableDiffusionXLPipeline.from_pretrained("/imodels/realvisxl-v5", torch_dtype=torch.float16, variant="fp16")
    pipe.enable_model_cpu_offload()
    NEG = "ground, trees, buildings, birds, plane, sun, text, watermark, frame, cartoon, drawing"
    out = {}
    for name, prompt, seeds in CLOUDS:
        for s in seeds:
            g = torch.Generator("cpu").manual_seed(s)
            im = pipe(prompt=prompt, negative_prompt=NEG if name != "moon" else "text, watermark, frame, stars",
                      width=1344, height=768, num_inference_steps=30, guidance_scale=6.0, generator=g).images[0]
            im.save(dst / f"raw-{name}-{s}.png")
            a = np.asarray(im, dtype=np.float32)
            edge = np.concatenate([a[:6].reshape(-1, 3), a[-6:].reshape(-1, 3), a[:, :6].reshape(-1, 3), a[:, -6:].reshape(-1, 3)])
            bg = np.median(edge, 0)
            if name == "moon":                               # black background: alpha from brightness
                al = np.clip((a.max(2) - 18) / 50, 0, 1)
            else:                                            # sky background: alpha from distance to the sky colour
                al = np.clip((np.linalg.norm(a - bg, axis=2) - 14) / 70, 0, 1)
            al = np.array(Image.fromarray((al * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(1.2)), np.float32) / 255
            fg = np.clip((a - (1 - al[..., None]) * bg) / np.maximum(al[..., None], 0.05), 0, 255)   # un-mix the sky
            rgba = Image.fromarray(np.dstack([fg, al * 255]).astype(np.uint8), "RGBA")
            bb = rgba.getchannel("A").point(lambda v: 255 if v > 8 else 0).getbbox()
            if bb: rgba = rgba.crop(bb)
            rgba.thumbnail((1024, 1024))
            rgba.save(dst / f"{name}-{s}.webp", quality=82, method=6)
            out[f"{name}-{s}"] = {"w": rgba.width, "h": rgba.height, "bg": [round(float(v)) for v in bg],
                                  "cover": round(float(al.mean()), 3)}
            print(name, s, out[f"{name}-{s}"], flush=True)
    (dst / "clouds.json").write_text(json.dumps(out, indent=1))
    print("Outcome:", len(out), "cloud / moon sprites ->", dst)
