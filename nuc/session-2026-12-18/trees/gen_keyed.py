# 12-18 Jason: trees on a flat HIGH-CONTRAST backdrop so they key cleanly (white backdrops left white fringes; a
# prompted magenta/green backdrop was ignored). Trick: img2img from a flat orange canvas (trees are green/brown, so
# orange never appears in them); the model keeps the canvas colour around the tree. Runs inside the imagine container
# (RealVisXL v5, /models). Usage: python gen_keyed.py <name> "<subject>" <w> <h> <seed>... -> /tmp/keyed/<name>-s<seed>.png
import sys, os, torch
from PIL import Image
from diffusers import StableDiffusionXLImg2ImgPipeline
name, subj, w, h, seeds = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), [int(s) for s in sys.argv[5:]]
OUT = "/tmp/keyed"; os.makedirs(OUT, exist_ok=True)
pipe = StableDiffusionXLImg2ImgPipeline.from_pretrained("/models/realvisxl-v5", torch_dtype=torch.float16, variant="fp16", use_safetensors=True).to("cuda")
pipe.enable_vae_slicing()
canvas = Image.new("RGB", (w, h), (255, 120, 0))   # 12-18 v2: a rough tree shape on the orange (crown + trunk), so the
from PIL import ImageDraw, ImageFilter                # model paints a tree there and keeps the orange around it
dr = ImageDraw.Draw(canvas)
dr.rectangle((w * .47, h * .6, w * .53, h * .93), fill=(84, 62, 40))
dr.ellipse((w * .16, h * .08, w * .84, h * .7), fill=(58, 92, 44))
canvas = canvas.filter(ImageFilter.GaussianBlur(6))
if os.getenv("INIT"):   # 12-18 v3: a realistic white-backdrop tree with its white swapped for orange; a light pass blends the edges
    canvas = Image.open(os.getenv("INIT")).convert("RGB"); w, h = canvas.size
P = (f"photo of {subj}, isolated on a flat solid " + os.getenv("BGWORD", "bright orange") + " background, studio backdrop, whole subject in frame, "
     "sharp natural leaf edges, soft daylight, photorealistic")
NEG = "sky, clouds, grass, ground, field, water, horizon, landscape, gradient, shadow, white background, text, watermark, cartoon"
for s in seeds:
    f = f"{OUT}/{name}-s{s}.png"
    if os.path.exists(f): continue
    im = pipe(prompt=P, negative_prompt=NEG, image=canvas, strength=float(os.getenv('STRENGTH', '0.78')), num_inference_steps=34, guidance_scale=6.0,
              generator=torch.Generator("cuda").manual_seed(s)).images[0]
    im.save(f); print("done", f, flush=True)
