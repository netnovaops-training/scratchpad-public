"""12-18 Jason: beta-only ivy-pond plate with the white lilies painted out (the "filter"), so the hydrangea
rows replace them instead of hiding them. Finds ivy petals (very bright, low-saturation pixels below the far
bank, never the gravel path), grows that mask, inpaints it with RealVisXL (SDXL inpaint), and pastes only the
masked part back over the untouched photo. Run in the imagine container: python nolily.py in.webp out.webp"""
import sys, numpy as np, torch
from PIL import Image, ImageFilter
from diffusers import StableDiffusionXLInpaintPipeline, AutoencoderKL
src, dst = sys.argv[1], sys.argv[2]
V, S, Y = (float(a) for a in (sys.argv[3:6] if len(sys.argv) > 5 else (.80, .22, .19)))   # pass 2: looser, near bank only (shaded buds)
im = Image.open(src).convert("RGB"); W, H = im.size
hsv = np.asarray(im.convert("HSV")).astype(np.float32) / 255
ys, xs = np.mgrid[0:H, 0:W] / np.array([H, W])[:, None, None]
white = (hsv[..., 2] > V) & (hsv[..., 1] < S) & (ys > Y) & ((Y < .3) | (xs < .02 + .55 * (ys - .3) / .7 + .1))
path = (ys > .4) & (xs < .03 + .19 * np.clip((ys - .4) / .6, 0, 1))      # gravel path stays
m = Image.fromarray(((white & ~path) * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(9)).filter(ImageFilter.MaxFilter(7))
m.save(dst + ".mask.png"); print("mask px", int((np.asarray(m) > 0).mean() * 1000) / 10, "%")
vae = AutoencoderKL.from_pretrained("madebyollin/sdxl-vae-fp16-fix", torch_dtype=torch.float16)
p = StableDiffusionXLInpaintPipeline.from_pretrained("/models/realvisxl-v5", vae=vae, torch_dtype=torch.float16, variant="fp16",
                                                     use_safetensors=True, add_watermarker=False).to("cuda")
p.enable_vae_tiling()
out = p(prompt="pond bank of lush green leaves, green ivy pads floating on calm water, no flowers, natural summer daylight photograph",
        negative_prompt="flowers, white flowers, blossoms, petals, lilies, buds", image=im, mask_image=m, width=W, height=H,
        strength=.99, num_inference_steps=36, guidance_scale=6, generator=torch.Generator("cuda").manual_seed(int(Y * 100))).images[0]
soft = m.filter(ImageFilter.GaussianBlur(3))
Image.composite(out.resize((W, H)), im, soft).save(dst, quality=90)
print("ok", dst)
