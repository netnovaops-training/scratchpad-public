"""Split pre-rendered scenes into depth layers (Jason 12-17: "the background itself with its trees or mountains ...
can we do that with the backgrounds"). SegFormer (ADE20K) labels each pixel, then per scene:
  sky       the whole picture with everything that is not sky painted over from the sky around it (OpenCV inpaint
            at 1/4 size, scaled back up, used only where the sky was hidden), so any layer can sit on it
  mountains mountain + hill pixels above the lawn line (alpha)
  trees     tree / plant / palm pixels above the lawn line (the far tree line, alpha)
  ground    everything from the lawn line down that is not sky, plus near objects (alpha)
Edges are softened 1.5 px. Out: OUT/<scene>/{sky,mountains,trees,ground}.webp + a check sheet with the layers
pulled apart (each one raised a little more) to see they come apart cleanly.
Usage: depth_layers.py SCENE_DIR SLOTS_JSON OUT_DIR SHEET [name-filter ...]"""
import json, sys, pathlib
import numpy as np, torch, cv2
from PIL import Image, ImageFilter, ImageDraw
from transformers import SegformerForSemanticSegmentation, SegformerImageProcessor
src, slots, out, sheet = pathlib.Path(sys.argv[1]), json.load(open(sys.argv[2])), pathlib.Path(sys.argv[3]), sys.argv[4]
only = sys.argv[5:]
N = "nvidia/segformer-b2-finetuned-ade-512-512"; dev = "cuda" if torch.cuda.is_available() else "cpu"
proc = SegformerImageProcessor.from_pretrained(N); model = SegformerForSemanticSegmentation.from_pretrained(N).to(dev).eval()
ids = lambda *ns: [i for i, n in model.config.id2label.items() if n.split(",")[0].strip() in ns]
SKY, MTN, TREE = ids("sky"), ids("mountain", "hill"), ids("tree", "plant", "palm")
GRND = ids("floor", "road", "grass", "sidewalk", "earth", "field", "sand", "path", "dirt track", "land", "water", "rock", "snow")
rows = []
for f in sorted(src.glob("*.webp")):
    if only and not any(o in f.stem for o in only): continue
    im = Image.open(f).convert("RGB"); W, H = im.size
    with torch.no_grad(): lg = model(**proc(images=im, return_tensors="pt").to(dev)).logits
    lab = torch.nn.functional.interpolate(lg, size=(H, W), mode="bilinear").argmax(1)[0].cpu().numpy()
    g = (slots.get(f.stem) or {}).get("g", .62); gy = int(g * H)
    # v2 (12-17): split by what each pixel is, not by a straight line, so ground and trees interlock with no seam
    sky = np.isin(lab, SKY); mtn = np.isin(lab, MTN); gl = np.isin(lab, GRND)
    above = np.zeros((H, W), bool); above[:gy] = True
    mtn &= above
    grd = gl & ~above | (gl & above & (np.arange(H)[:, None] > gy - .08 * H))      # ground, and lawn that rises a bit
    tree = ~sky & ~mtn & ~grd                                                        # tree line, houses, hedges, near trees
    # the ground layer is whole below its own top edge (holes where trees stood are filled, for parallax)
    col_top = np.where(grd.any(0), grd.argmax(0), H)
    ground = np.arange(H)[:, None] >= col_top[None, :]
    # sky: inpaint what the mountains, trees and ground hide (at 1/4 size: the sky is smooth)
    a = np.asarray(im); small = cv2.resize(a, (W // 4, H // 4), interpolation=cv2.INTER_AREA)
    hole = cv2.resize((~sky).astype(np.uint8) * 255, (W // 4, H // 4), interpolation=cv2.INTER_NEAREST)
    filled = cv2.resize(cv2.inpaint(small, hole, 9, cv2.INPAINT_TELEA), (W, H), interpolation=cv2.INTER_CUBIC)
    skyimg = np.where(sky[..., None], a, filled)
    gsmall = cv2.resize(a, (W // 4, H // 4), interpolation=cv2.INTER_AREA)
    ghole = cv2.resize((ground & ~grd).astype(np.uint8) * 255, (W // 4, H // 4), interpolation=cv2.INTER_NEAREST)
    gfill = cv2.resize(cv2.inpaint(gsmall, ghole, 7, cv2.INPAINT_TELEA), (W, H), interpolation=cv2.INTER_CUBIC)
    gimg = Image.fromarray(np.where((ground & ~grd)[..., None], gfill, a).astype(np.uint8))
    d = out / f.stem; d.mkdir(parents=True, exist_ok=True)
    Image.fromarray(skyimg.astype(np.uint8)).save(d / "sky.webp", "WEBP", quality=70)
    layers = {}
    for name, m in (("mountains", mtn), ("trees", tree), ("ground", ground)):
        al = Image.fromarray((m * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(1.5))
        L = (gimg if name == "ground" else im).copy().convert("RGBA"); L.putalpha(al); L.save(d / f"{name}.webp", "WEBP", quality=75); layers[name] = L
    # check: sky, then each layer raised a bit more, so the gaps show where a layer is missing pieces
    t = Image.fromarray(skyimg.astype(np.uint8)).convert("RGBA")
    for k, name in enumerate(("mountains", "trees", "ground")):
        t.alpha_composite(layers[name], (0, -int(H * .04 * (3 - k))))
    strip = [Image.fromarray(skyimg.astype(np.uint8)).resize((300, round(300 * H / W)))] + \
            [Image.alpha_composite(Image.new("RGBA", layers[n].size, (255, 0, 255, 255)), layers[n]).convert("RGB").resize((300, round(300 * H / W))) for n in ("mountains", "trees", "ground")] + \
            [im.resize((300, round(300 * H / W))), t.convert("RGB").resize((300, round(300 * H / W)))]
    rows.append((f.stem, strip))
tw, th = rows[0][1][0].size
S = Image.new("RGB", (tw * 6, (th + 14) * len(rows)), "white"); dr = ImageDraw.Draw(S)
for r, (name, strip) in enumerate(rows):
    for c, t in enumerate(strip): S.paste(t, (c * tw, r * (th + 14) + 14))
    dr.text((4, r * (th + 14)), name + "   sky | mountains | tree line | ground | original | pulled apart", fill=(0, 0, 0))
S.save(sheet, quality=80); print(len(rows), "scenes split")
