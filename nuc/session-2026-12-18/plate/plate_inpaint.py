"""12-18 general plate inpaint for beta scene plates: paint out polygon areas (photo fractions) with RealVisXL
SDXL inpaint and paste only those areas back over the untouched photo.
python plate_inpaint.py in.webp out.webp '<prompt>' '<negative>' '[[[x,y],...],...]' [seed]
Used for: ivy-pond waterline grass fringe -> low bank, so the swaying sprite grass row replaces it (Jason: "just at the edge")."""
import sys, json, torch
from PIL import Image, ImageDraw, ImageFilter
from diffusers import StableDiffusionXLInpaintPipeline, AutoencoderKL
src, dst, prompt, neg, polys = sys.argv[1:6]; seed = int(sys.argv[6]) if len(sys.argv) > 6 else 11
im = Image.open(src).convert("RGB"); W, H = im.size
m = Image.new("L", (W, H), 0); d = ImageDraw.Draw(m)
for P in json.loads(polys): d.polygon([(x * W, y * H) for x, y in P], fill=255)
m.save(dst + ".mask.png")
vae = AutoencoderKL.from_pretrained("madebyollin/sdxl-vae-fp16-fix", torch_dtype=torch.float16)
p = StableDiffusionXLInpaintPipeline.from_pretrained("/models/realvisxl-v5", vae=vae, torch_dtype=torch.float16, variant="fp16",
                                                     use_safetensors=True, add_watermarker=False).to("cuda")
p.enable_vae_tiling()
out = p(prompt=prompt, negative_prompt=neg, image=im, mask_image=m, width=W, height=H, strength=.99, num_inference_steps=36,
        guidance_scale=6, generator=torch.Generator("cuda").manual_seed(seed)).images[0]
Image.composite(out.resize((W, H)), im, m.filter(ImageFilter.GaussianBlur(4))).save(dst, quality=90)
print("ok", dst)
