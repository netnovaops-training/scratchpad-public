"""Living-garden spike (12-17): for each scene, a small copy (518 px), Depth Anything V2 Small (how far each pixel is)
and SegFormer-B2 ADE20K (grass / earth / floor / water / sky / plant ...). Runs on the CPU (the GPU was busy drawing).
Writes per scene: <name>-depth.png, <name>-seg.png, and a sheet of a few with the ground areas tinted.
usage: depth_spots.py OUT_DIR scene.webp..."""
import sys, json, pathlib, time
import numpy as np
from PIL import Image
from transformers import pipeline
out = pathlib.Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
depth = pipeline("depth-estimation", model="depth-anything/Depth-Anything-V2-Small-hf", device=-1)
seg = pipeline("image-segmentation", model="nvidia/segformer-b2-finetuned-ade-512-512", device=-1)
GROUND = {"grass", "earth", "floor", "field", "path", "sidewalk", "road", "sand", "dirt track", "land", "rug"}
WATER = {"water", "sea", "river", "lake", "pool"}
summary = {}
for f in map(pathlib.Path, sys.argv[2:]):
    t = time.time()
    im = Image.open(f).convert("RGB"); im.thumbnail((518, 518)); im.save(out / f"{f.stem}-small.jpg", quality=80)
    d = depth(im)["depth"]; d.save(out / f"{f.stem}-depth.png")
    parts = seg(im); w, h = im.size
    g = np.zeros((h, w), bool); wa = np.zeros((h, w), bool); labels = {}
    for p in parts:
        m = np.asarray(p["mask"]) > 0; labels[p["label"]] = round(float(m.mean()), 3)
        if p["label"] in GROUND: g |= m
        if p["label"] in WATER: wa |= m
    ov = np.asarray(im).astype(float)
    ov[g] = ov[g] * .45 + np.array([255, 220, 0]) * .55
    ov[wa] = ov[wa] * .45 + np.array([0, 140, 255]) * .55
    Image.fromarray(ov.astype(np.uint8)).save(out / f"{f.stem}-ground.jpg", quality=80)
    summary[f.stem] = {"ground": round(float(g.mean()), 3), "water": round(float(wa.mean()), 3), "labels": labels, "sec": round(time.time() - t, 1)}
    print(f.stem, summary[f.stem]["ground"], summary[f.stem]["water"], summary[f.stem]["sec"], "s", flush=True)
json.dump(summary, open(out / "summary.json", "w"), indent=1)
