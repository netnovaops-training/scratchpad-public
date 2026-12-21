"""12-18: inpaint a small far-away area at full model size. A full-plate pass could not draw hydrangeas in a
~50 px tall far-bank strip (came out as green smears), so: crop a box around the polygon, scale it up to ~1536 px
wide, inpaint there, scale back down and paste only the masked part over the plate.
python zoom_inpaint.py in out '<prompt>' '<neg>' '[[x,y],...]' seed x0,y0,x1,y1   (photo fractions)"""
import sys, json, torch
from PIL import Image, ImageDraw, ImageFilter
from diffusers import StableDiffusionXLInpaintPipeline, AutoencoderKL
src, dst, prompt, neg, poly, seed, box = sys.argv[1:8]
STR = float(sys.argv[8]) if len(sys.argv) > 8 else .99   # 12-18: .99 repainted algae as neon blobs + teal water; ~.5 keeps the real water
FEA = float(sys.argv[9]) if len(sys.argv) > 9 else 2
im = Image.open(src).convert("RGB"); W, H = im.size
x0, y0, x1, y1 = [float(v) for v in box.split(",")]; bx = (round(x0 * W), round(y0 * H), round(x1 * W), round(y1 * H))
m = Image.new("L", (W, H), 0); ImageDraw.Draw(m).polygon([(x * W, y * H) for x, y in json.loads(poly)], fill=255)
c, cm = im.crop(bx), m.crop(bx); s = 1536 / c.width
cw, ch = 1536, max(256, round(c.height * s / 8) * 8)
vae = AutoencoderKL.from_pretrained("madebyollin/sdxl-vae-fp16-fix", torch_dtype=torch.float16)
p = StableDiffusionXLInpaintPipeline.from_pretrained("/models/realvisxl-v5", vae=vae, torch_dtype=torch.float16, variant="fp16",
                                                     use_safetensors=True, add_watermarker=False).to("cuda")
p.enable_vae_tiling()
out = p(prompt=prompt, negative_prompt=neg, image=c.resize((cw, ch), Image.LANCZOS), mask_image=cm.resize((cw, ch)), width=cw, height=ch,
        strength=STR, num_inference_steps=36, guidance_scale=6, generator=torch.Generator("cuda").manual_seed(int(seed))).images[0]
small = out.resize(c.size, Image.LANCZOS)
res = im.copy(); res.paste(Image.composite(small, c, cm.filter(ImageFilter.GaussianBlur(FEA))), bx[:2])
res.save(dst, quality=92); m.save(dst + ".mask.png"); print("ok", dst, (cw, ch))
