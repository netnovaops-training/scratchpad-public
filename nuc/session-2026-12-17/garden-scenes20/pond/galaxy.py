"""galaxy.py - 12-18 Jason: "render a few one-time images of what the galaxy looks like from Earth in the northern
hemisphere" for clear nights at the lake (a remote dark-sky place). Text-to-image (RealVisXL v5), sky only: the
Milky Way band arching low across a black sky, stars, no land. Wide (1536 x 512): the engine maps it over the
scene's sky band. Usage (animate-pilot container): python galaxy.py OUT.png SEED "season words"
Outcome: written 2026-12-18."""
import sys, torch
from diffusers import StableDiffusionXLPipeline
out, seed, extra = sys.argv[1], int(sys.argv[2]), sys.argv[3]
pipe = StableDiffusionXLPipeline.from_pretrained("/imodels/realvisxl-v5", torch_dtype=torch.float16, variant="fp16")
pipe.enable_model_cpu_offload()
p = ("astrophotography of the Milky Way seen from the northern hemisphere at a remote dark sky site, " + extra +
     ", thousands of fine stars, soft dust lanes, natural colours, black night sky, wide panorama, only sky, no ground")
neg = "landscape, trees, mountains, ground, horizon, people, text, watermark, frame, cartoon, planet, nebula close-up, oversaturated"
img = pipe(prompt=p, negative_prompt=neg, width=1536, height=512, num_inference_steps=32, guidance_scale=6.0,
           generator=torch.Generator("cpu").manual_seed(seed)).images[0]
img.save(out); print("Outcome: galaxy ->", out)
