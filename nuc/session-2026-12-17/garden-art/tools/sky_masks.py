"""12-17 sky masks (Jason: stars and northern lights as layers over any picture, only in the sky). SegFormer (ADE20K)
'sky' label per pixel -> a small PNG whose alpha is the sky, soft-edged, 240 px wide (CSS mask-image scales it).
Usage: sky_masks.py IN_DIR OUT_DIR"""
import sys, pathlib
import numpy as np, torch
from PIL import Image, ImageFilter
from transformers import SegformerForSemanticSegmentation, SegformerImageProcessor
src, out = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2]); out.mkdir(parents=True, exist_ok=True)
N = "nvidia/segformer-b2-finetuned-ade-512-512"; dev = "cuda" if torch.cuda.is_available() else "cpu"
proc = SegformerImageProcessor.from_pretrained(N); model = SegformerForSemanticSegmentation.from_pretrained(N).to(dev).eval()
tot = 0
for f in sorted(src.glob("*.webp")):
    im = Image.open(f).convert("RGB")
    with torch.no_grad(): lg = model(**proc(images=im, return_tensors="pt").to(dev)).logits
    h = round(240 * im.size[1] / im.size[0])
    sky = (torch.nn.functional.interpolate(lg, size=(h, 240), mode="bilinear").argmax(1)[0].cpu().numpy() == 2)
    a = Image.fromarray((sky * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(1.5))
    m = Image.new("LA", (240, h), 255); m.putalpha(a); m.save(out / (f.stem + ".png"), optimize=True)
    tot += (out / (f.stem + ".png")).stat().st_size
print(len(list(out.glob("*.png"))), "masks", round(tot / 1024), "KB")
