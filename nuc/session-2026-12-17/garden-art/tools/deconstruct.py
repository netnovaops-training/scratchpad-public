"""Take the pre-rendered scenes apart into sprites (Jason 12-17: "deconstruct the images to get all the elements that
made them like square bushes, houses ... cut out the items on the pictures and make them sprites").
1. SegFormer (ADE20K) labels each scene; each connected patch of a wanted class (tree, plant, flower, house,
   building, fence, rock, palm, bench, pot, lamp, fountain, sculpture) is a candidate.
2. Kept only when whole: bigger than 0.4% of the picture, not touching the left, right or bottom edge (cut off),
   not too thin, and its base below the scene's lawn line (standing on the ground, not a hill far away).
3. The candidate's box (+8% margin) is cropped from the full picture and saved for the BiRefNet cut (cut_bire.py),
   which gives the clean edge. Its height in metres comes from where it stands: s = (base - hz) / (1 - hz),
   metres = box height / (s * 0.31 * picture height), the same model the page uses to size items.
Out: OUT_DIR/<scene>__<class>-<n>.png + OUT_DIR/meta.json {file: {class, m, scene, place, season}}.
Usage: deconstruct.py SCENE_DIR SLOTS_JSON OUT_DIR [max_per_scene]"""
import json, sys, pathlib
import numpy as np, torch
from PIL import Image
import cv2
from transformers import SegformerForSemanticSegmentation, SegformerImageProcessor
src, slots, out = pathlib.Path(sys.argv[1]), json.load(open(sys.argv[2])), pathlib.Path(sys.argv[3])
cap = int(sys.argv[4]) if len(sys.argv) > 4 else 6
out.mkdir(parents=True, exist_ok=True)
N = "nvidia/segformer-b2-finetuned-ade-512-512"; dev = "cuda" if torch.cuda.is_available() else "cpu"
proc = SegformerImageProcessor.from_pretrained(N); model = SegformerForSemanticSegmentation.from_pretrained(N).to(dev).eval()
names = model.config.id2label
WANT = {"tree": "tree", "plant": "shrub", "flower": "flowers", "house": "house", "building": "building", "fence": "fence",
        "rock": "rock", "palm": "palm", "bench": "bench", "flowerpot": "pot", "pot": "pot", "streetlight": "lamp",
        "fountain": "fountain", "sculpture": "statue", "hut": "hut", "shed": "shed", "pergola": "pergola"}
IDS = {i: WANT[n.split(",")[0].strip()] for i, n in names.items() if n.split(",")[0].strip() in WANT}
MPX, Wk = .31, 512
meta = {}
for f in sorted(src.glob("*.webp")):
    sp = slots.get(f.stem); g = sp["g"] if sp else .62; hz = max(.2, g - .06)
    im = Image.open(f).convert("RGB"); FW, FH = im.size
    with torch.no_grad(): lg = model(**proc(images=im, return_tensors="pt").to(dev)).logits
    h = round(Wk * FH / FW)
    lab = torch.nn.functional.interpolate(lg, size=(h, Wk), mode="bilinear").argmax(1)[0].cpu().numpy()
    found = []
    for cid, cname in IDS.items():
        n, comp, stats, _ = cv2.connectedComponentsWithStats((lab == cid).astype(np.uint8), connectivity=8)
        for k in range(1, n):
            x0, y0, bw0, bh0, area = stats[k]; x1, y1 = x0 + bw0, y0 + bh0
            if area < .004 * h * Wk or x0 <= 1 or x1 >= Wk - 1 or y1 >= h - 1: continue     # small or cut off by the frame
            bw, bh = x1 - x0, y1 - y0
            if bw < 12 or bh < 12 or max(bw / bh, bh / bw) > 6: continue
            base = y1 / h
            if base < g - .02: continue                                                  # not standing on our ground
            s = max(.05, (base - hz) / (1 - hz)); m = round((bh / h) / (s * MPX), 2)
            if m > 25: continue
            found.append((area, cname, x0, y0, x1, y1, m))
    found.sort(reverse=True)
    cnt = {}
    for area, cname, x0, y0, x1, y1, m in found[:cap]:
        cnt[cname] = cnt.get(cname, 0) + 1
        mx, my = (x1 - x0) * .08, (y1 - y0) * .08
        box = (max(0, (x0 - mx) / Wk * FW), max(0, (y0 - my) / h * FH), min(FW, (x1 + mx) / Wk * FW), min(FH, (y1 + my) / h * FH))
        name = f"{f.stem}__{cname}-{cnt[cname]}.png"
        im.crop(tuple(int(v) for v in box)).save(out / name)
        place, season = f.stem.split("-")[:2]
        meta[name] = {"class": cname, "m": m, "scene": f.stem, "place": place, "season": season}
json.dump(meta, open(out / "meta.json", "w"), indent=1)
by = {}
for v in meta.values(): by[v["class"]] = by.get(v["class"], 0) + 1
print(len(meta), "candidates from", len(list(src.glob("*.webp"))), "scenes:", by)
