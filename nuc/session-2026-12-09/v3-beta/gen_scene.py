"""gen_scene.py - one connected "look up" scene per /home theme, built by outpainting (RealVisXL V5.0), 2026-12-09.

Jason 12-09: "all these images are connected, can they be stitched and then be used to look up to see a massive
black hole ... make a pan and tilt to it". The separate skies can't be stitched (each seed has its own stars), so the
GPU grows ONE canvas instead: the picked sky (gen_theme_bg.py output) sits at the bottom centre, then overlapping
1024 px tiles are inpainted row by row, bottom to top, each one seeing 256 px of what is already painted. The prompt
changes with height: horizon sky -> upper sky -> the theme's "look up" moment at the top centre (Deep Space: a huge
black hole; the page's lens canvas is laid over it). Answers 12-09: scroll tilts + slow drift pans, every theme,
full page, lens merged with the painted hole.
  python gen_scene.py THEME SEED_IMAGE [--size 4096]     (stop Ollama first)
Output: out/scene/<theme>-scene.png (full) + <theme>-scene-2048.webp / -3072.webp + <theme>-tiles.log
"""
import sys
from pathlib import Path

import numpy as np
import torch
from diffusers import StableDiffusionXLInpaintPipeline
from PIL import Image, ImageFilter

sys.path.insert(0, str(Path(__file__).parent))
from gen_theme_bg import MODEL, NEG   # noqa: E402  same model + negative prompt as the skies

OUT = Path(__file__).with_name("out") / "scene"
TILE, STRIDE = 1024, 768   # 256 px overlap: every tile continues the painted edge
PHOTO = "photorealistic, ultra detailed night sky photograph, natural colours, cinematic 35mm film"

# theme -> (lower sky, upper sky, top-centre moment, top edge). Moment = what you see when you tilt all the way up.
BANDS = {
    "deep-space": ("dense Milky Way star field above a dark horizon, purple and orange dust",
                   "deep space star field, thin purple nebula dust, countless stars",
                   "a massive black hole filling the sky directly overhead, bright orange and gold accretion disk "
                   "bending light around a perfectly black centre, gravitational lensing of the stars, Interstellar",
                   "the outer edge of a huge glowing orange accretion disk, warped starlight, deep black space"),
    "horizon": ("dusk sky with orange glow near the horizon", "deep violet twilight sky with first stars",
                "a thin crescent moon high overhead in a deep indigo sky full of stars", "indigo night sky, stars"),
    "aurora": ("green aurora low over snowy plain", "tall green and violet aurora curtains rising overhead",
               "aurora corona directly overhead, green and violet rays converging to a point, stars",
               "violet aurora rays, dark polar sky, stars"),
    "grove": ("warm dusk glow above a low tree line", "dusk sky fading to deep teal, first stars",
              "the Milky Way arching directly overhead through a ring of tall pine treetops seen from below",
              "pine branch silhouettes against a starry sky"),
    "beach": ("soft peach and coral clouds above a calm sea", "warm blue tropical sky with scattered clouds",
              "the sun blazing directly overhead through soft clouds, glowing sun rays, warm tropical light",
              "bright blue sky with soft white clouds"),
    "garden": ("soft pink and lilac dusk sky", "lavender evening sky with wispy clouds",
               "a huge pale full moon overhead framed by drifting cherry blossom petals",
               "lilac evening sky with a few drifting petals"),
    "sky": ("bright blue sky above a low green horizon", "towering white cumulus clouds in a deep blue sky",
            "looking straight up into a ring of towering sunlit cumulus clouds around a deep blue opening",
            "deep blue sky with bright cloud tops"),
    "carnival": ("violet and amber dusk sky with string light bokeh", "violet evening sky with first stars",
                 "colourful fireworks bursting directly overhead in a violet night sky, glittering sparks",
                 "violet night sky with faint firework smoke and stars"),
    "vacation": ("warm orange sunset sky above still lake mountains", "teal and orange sunset sky with soft clouds",
                 "a sky full of glowing pink and gold sunset clouds directly overhead", "teal evening sky"),
    "travel": ("sunrise gold above a sea of clouds", "pale blue morning sky above the clouds",
               "a jet airliner passing high overhead leaving long white contrails across a deep blue sky",
               "deep blue high altitude sky"),
}


def band(theme, y0, size, x0):
    """Prompt for a tile by its height (0 = top) and distance from the centre line."""
    lo, mid, moment, edge = BANDS[theme]
    up = 1 - (y0 + TILE / 2) / size          # 0 at the bottom, 1 at the top
    off = abs(x0 + TILE / 2 - size / 2) / (size / 2)
    if up > 0.7:
        return (moment if off < 0.35 else edge) + ", " + PHOTO
    return (mid if up > 0.35 else lo) + ", " + PHOTO


def main(theme, seed_img, size=4096):
    OUT.mkdir(parents=True, exist_ok=True)
    p = StableDiffusionXLInpaintPipeline.from_pretrained(MODEL, torch_dtype=torch.float16, variant="fp16",
                                                         use_safetensors=True)
    p.to("cuda"); p.vae.enable_tiling()
    canvas = Image.new("RGB", (size, size), "black")
    known = np.zeros((size, size), bool)
    seed = Image.open(seed_img).convert("RGB")
    sw = size // 2; sh = round(seed.height * sw / seed.width)
    canvas.paste(seed.resize((sw, sh), Image.LANCZOS), ((size - sw) // 2, size - sh))
    known[size - sh:, (size - sw) // 2:(size + sw) // 2] = True
    xs = list(range(0, size - TILE + 1, STRIDE)); xs[-1] = size - TILE
    ys = list(range(size - TILE, -1, -STRIDE)); ys[-1] = 0
    # bottom row first, centre outward, so each tile touches painted pixels
    xs.sort(key=lambda x: abs(x + TILE / 2 - size / 2))
    log = open(OUT / f"{theme}-tiles.log", "w", encoding="utf-8")
    n = 0
    for y in ys:
        for x in xs:
            k = known[y:y + TILE, x:x + TILE]
            if k.all():
                continue
            m = Image.fromarray((~k * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(17)) \
                     .filter(ImageFilter.GaussianBlur(24))   # feathered: the seam is repainted softly
            crop = canvas.crop((x, y, x + TILE, y + TILE))
            prompt = band(theme, y, size, x)
            im = p(prompt, image=crop, mask_image=m, negative_prompt=NEG, strength=0.99, width=TILE, height=TILE,
                   num_inference_steps=32, guidance_scale=6.0,
                   generator=torch.Generator("cuda").manual_seed(7000 + n)).images[0]
            # paste back through the soft mask so old pixels stay where the mask is 0
            canvas.paste(im, (x, y), m)
            known[y:y + TILE, x:x + TILE] = True
            n += 1
            print(f"tile {n} x={x} y={y} {prompt[:60]}", file=log, flush=True)
            print("tile", n, flush=True)
    canvas.save(OUT / f"{theme}-scene.png")
    for w in (2048, 3072):
        canvas.resize((w, w), Image.LANCZOS).save(OUT / f"{theme}-scene-{w}.webp", quality=82, method=6)
    print("scene", theme, flush=True)


if __name__ == "__main__":
    a = sys.argv[1:]
    sz = int(a[a.index("--size") + 1]) if "--size" in a else 4096
    main(a[0], a[1], sz)
