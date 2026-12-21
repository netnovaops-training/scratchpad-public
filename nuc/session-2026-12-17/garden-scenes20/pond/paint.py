"""paint.py - Garden Live 2b/6 (12-17): paint creatures (inpaint) or a snow edition (img2img) onto a scene still.
Why: VACE alone cannot add a creature reliably (plan 2b), so the frog cluster / alligator / turtle are painted first with
the same model that drew the 20 scenes (RealVisXL v5, imagine_models volume), then VACE animates them inside masks.
Usage (inside ai-stack/animate-pilot, -v ai-stack_imagine_models:/imodels:ro):
  python paint.py inpaint IN.png OUT.png CX CY RW RH "prompt" [strength]
      paints inside an ellipse (centre CX,CY, radii RW,RH, full-image px). Works on a 768 px box around the centre,
      upscaled to 1024 for SDXL, pasted back with a feathered edge. Also writes OUT-layer.png = RGBA cut-out of the
      painted area only (what the page fades in over the still).
  python paint.py snow IN.png OUT.png "prompt" [strength]
      whole-picture img2img at low strength: same layout, snow-topped (winter edition, plan 6/7).
Outcome: written 2026-12-17, first run pending.
"""
import sys
import numpy as np, torch
from PIL import Image, ImageDraw, ImageFilter

MODEL = "/imodels/realvisxl-v5"
NEG = "cartoon, drawing, blurry, deformed, extra limbs, text, watermark, frame"
mode, src, out = sys.argv[1], sys.argv[2], sys.argv[3]
img = Image.open(src).convert("RGB")
gen = torch.Generator("cpu").manual_seed(int(__import__("os").environ.get("SEED", 7)))

if mode == "inpaint":
    from diffusers import StableDiffusionXLInpaintPipeline
    cx, cy, rw, rh = map(int, sys.argv[4:8])
    prompt, strength = sys.argv[8], float(sys.argv[9]) if len(sys.argv) > 9 else 0.95
    B = 768
    x0 = min(max(cx - B // 2, 0), img.width - B)
    y0 = min(max(cy - B // 2, 0), img.height - B)
    box = img.crop((x0, y0, x0 + B, y0 + B))
    m = Image.new("L", (B, B), 0)
    ImageDraw.Draw(m).ellipse((cx - x0 - rw, cy - y0 - rh, cx - x0 + rw, cy - y0 + rh), fill=255)
    pipe = StableDiffusionXLInpaintPipeline.from_pretrained(MODEL, torch_dtype=torch.float16, variant="fp16")
    pipe.enable_model_cpu_offload()
    res = pipe(prompt=prompt, negative_prompt=NEG, image=box.resize((1024, 1024)), mask_image=m.resize((1024, 1024)),
               strength=strength, num_inference_steps=30, guidance_scale=6.0, generator=gen).images[0].resize((B, B))
    soft = m.filter(ImageFilter.GaussianBlur(10))
    full = img.copy()
    full.paste(Image.composite(res, box, soft), (x0, y0))
    full.save(out)
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    cut = res.copy(); cut.putalpha(soft)
    layer.paste(cut, (x0, y0))
    layer.save(out.replace(".png", "-layer.png"))
elif mode == "snow":
    from diffusers import StableDiffusionXLImg2ImgPipeline
    prompt, strength = sys.argv[4], float(sys.argv[5]) if len(sys.argv) > 5 else 0.45
    pipe = StableDiffusionXLImg2ImgPipeline.from_pretrained(MODEL, torch_dtype=torch.float16, variant="fp16")
    pipe.enable_model_cpu_offload()
    W, H = 1536, 832                                       # multiples of 8, the scene size
    res = pipe(prompt=prompt, negative_prompt=NEG, image=img.resize((W, H)), strength=strength,
               num_inference_steps=30, guidance_scale=6.0, generator=gen).images[0]
    res.resize(img.size).save(out)
elif mode == "plain":
    # 12-18 Jason "high contrast background so the cutting can be removed": one object painted alone on a plain
    # white background (text-to-image, no scene), so it can be keyed out cleanly (cutout_tree.py) and placed.
    # Usage: python paint.py plain IGNORED.png OUT.png "prompt" [W H]   (IN is unused; kept for the same arg order)
    from diffusers import StableDiffusionXLPipeline
    prompt = sys.argv[4]
    W, H = (int(sys.argv[5]), int(sys.argv[6])) if len(sys.argv) > 6 else (1152, 896)
    pipe = StableDiffusionXLPipeline.from_pretrained(MODEL, torch_dtype=torch.float16, variant="fp16")
    pipe.enable_model_cpu_offload()
    res = pipe(prompt=prompt, negative_prompt=NEG + ", landscape, grass, field, horizon, sky, clouds, ground, shadow, people",
               width=W, height=H, num_inference_steps=30, guidance_scale=6.5, generator=gen).images[0]
    res.save(out)
elif mode == "outpaint":
    # 12-18 Jason: a taller, believable sky above the lake. python paint.py outpaint IN.png OUT.png PAD "prompt"
    # Canvas = PAD px of new sky on top of the picture; the top rows are stretched up as a start, the new band plus a
    # 40 px overlap is repainted at 2/3 size (one SDXL pass), upscaled, and only the band is kept (the photo below is
    # pasted back untouched with a feathered seam). Writes OUT (full tall picture) and OUT-band.png (just the new sky).
    from diffusers import StableDiffusionXLInpaintPipeline
    pad, prompt = int(sys.argv[4]), sys.argv[5]
    W0, H0 = img.size; H1 = H0 + pad
    canvas = Image.new("RGB", (W0, H1)); canvas.paste(img, (0, pad))
    canvas.paste(img.crop((0, 0, W0, 24)).resize((W0, pad + 4)).filter(ImageFilter.GaussianBlur(30)), (0, 0))
    m = Image.new("L", (W0, H1), 0); ImageDraw.Draw(m).rectangle((0, 0, W0, pad + 40), fill=255)
    # optional 6th arg: the scene's skypack (R = sky): the photo's own sky is repainted too, so old and new sky are
    # one sky with no line where they meet (only sky pixels change; trees and everything else stay)
    skym = None
    if len(sys.argv) > 6:
        skym = Image.open(sys.argv[6]).split()[0].resize((W0, H0)).point(lambda v: 255 if v > 110 else 0).filter(ImageFilter.MaxFilter(5))
        m.paste(255, (0, pad), skym)
    s3 = 2 / 3; w3, h3 = 1024, int(round(H1 * s3 / 8)) * 8
    pipe = StableDiffusionXLInpaintPipeline.from_pretrained(MODEL, torch_dtype=torch.float16, variant="fp16")
    pipe.enable_model_cpu_offload()
    res = pipe(prompt=prompt, negative_prompt=NEG + ", border, frame, seam, split image", image=canvas.resize((w3, h3)),
               mask_image=m.resize((w3, h3)), strength=1.0, num_inference_steps=36, guidance_scale=6.0,
               width=w3, height=h3, generator=gen).images[0].resize((W0, H1), Image.LANCZOS)
    keep = Image.new("L", (W0, H1), 0); ImageDraw.Draw(keep).rectangle((0, 0, W0, pad + 18), fill=255)
    if skym is not None: keep.paste(255, (0, pad), skym.filter(ImageFilter.MaxFilter(9)))   # past the old sky edge: no grey fringe
    keep = keep.filter(ImageFilter.GaussianBlur(4 if skym is not None else 9))
    full = Image.composite(res, canvas, keep)
    full.save(out); full.crop((0, 0, W0, pad)).save(out.replace(".png", "-band.png"))
print("Outcome:", mode, "->", out)
