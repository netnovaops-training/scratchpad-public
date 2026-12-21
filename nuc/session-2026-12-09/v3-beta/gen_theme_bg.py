"""gen_theme_bg.py - realistic backgrounds for the 4 /home themes on the PC GPU (RTX 4070), 2026-12-09.

Jason 12-09: "Can the 4 themes use my gpu new model to generate the newer images for the themes and more realistic
backgrounds". Model: RealVisXL V5.0 (the newest image model on the PC, added 12-07; photoreal SDXL), text-to-image.

  python gen_theme_bg.py wide  [themes...]   4 candidates per theme, 1536x864 (header / desktop background)
  python gen_theme_bg.py phone THEME SEED     one phone crop, 864x1536, for a picked seed
  python gen_theme_bg.py sheet               contact sheet of the wide candidates -> out/sheet.jpg
Output: out/<theme>-<seed>-wide.png (+ .webp, quality 80). Stop Ollama first (it holds ~8.7 GB of the 12 GB).
Composition rule for every prompt: the left third stays dark and quiet, so the greeting and buttons stay readable.
"""
import sys
from pathlib import Path

OUT = Path(__file__).with_name("out"); OUT.mkdir(exist_ok=True)
MODEL = "SG161222/RealVisXL_V5.0"
# Jason 12-09: "Something that fits maybe under the city": the picture is the SKY BEHIND the header's skyline (the city
# is a canvas drawn on top), so every prompt is a ground-level sky with a low, flat, dark horizon at the very bottom and
# no buildings of its own; the left third stays quiet for the greeting.
QUIET = ("seen from the ground, a low flat dark horizon along the very bottom edge, no buildings, no city, "
         "the left third of the frame is dark empty sky, main subject upper right, wide cinematic composition")
PROMPTS = {
    # Jason 12-09: "redo the main one but keep the black hole and the stars going in": the page's own lens canvas
    # already draws the black hole with stars and small bodies spiralling in, so the picture is only the sky behind it.
    "deep-space": "photorealistic deep sky astrophotography, the Milky Way core band rising diagonally, faint purple and "
                  "warm orange nebula dust, dense natural starfield, a few bright stars, very dark sky, long exposure, "
                  "no black hole, no planets, no moon, " + QUIET,
    "horizon": "photorealistic twilight sky just before sunrise, deep violet sky fading to a thin bright orange glow on "
               "the horizon, a few last stars, a thin crescent moon, long exposure photograph, " + QUIET,
    "aurora": "photorealistic long exposure night photo, green and violet aurora borealis ribbons across a starry sky, "
              "faint snowy plain at the horizon, Iceland, " + QUIET,
    "grove": "photorealistic dusk sky over a silhouetted pine treeline low at the bottom, warm amber afterglow, soft "
             "mist, fireflies near the trees, green and gold tones, cinematic 35mm film, " + QUIET,
    # Jason 12-09: "I'll want to do one for a beach and a garden and a sky and a carnival", added to part 5's
    # garden / vacation / travel (answers: "Add to it", "Full set"). Same rule: sky behind the city, low horizon.
    "beach": "photorealistic tropical beach sky at golden hour, calm turquoise sea on a flat horizon at the bottom, "
             "a few palm silhouettes low at the far right edge, soft peach and coral clouds, " + QUIET,
    "garden": "photorealistic dusk sky over a blooming flower garden, a low line of roses and lavender silhouetted at "
              "the bottom, soft pink and lilac sky, gentle evening light, " + QUIET,
    "sky": "photorealistic bright daytime sky, deep blue with towering white cumulus clouds lit by the sun, a flat low "
           "green horizon at the bottom, crisp summer air, " + QUIET,
    "carnival": "photorealistic evening sky over a distant carnival, a small lit ferris wheel low at the far right, "
                "warm string light bokeh along the bottom, violet and amber dusk sky, festive, " + QUIET,
    "vacation": "photorealistic sunset over a still mountain lake, distant low mountains at the bottom reflecting in "
                "the water, warm orange and teal sky, peaceful, " + QUIET,
    "travel": "photorealistic sunrise sky above a sea of clouds, a thin airplane contrail crossing high, soft gold "
              "light, a flat cloud layer as the horizon at the bottom, " + QUIET,
}
NEG = ("text, letters, words, watermark, logo, signature, frame, border, people, person, face, cartoon, illustration, "
       "anime, painting, cgi render, oversaturated, lowres, blurry, jpeg artifacts, deformed, buildings, city, "
       "skyscrapers, houses, roads, cars, planet surface from orbit")
SEEDS = [11, 23, 37, 41]


def pipe():
    import torch
    from diffusers import StableDiffusionXLPipeline
    p = StableDiffusionXLPipeline.from_pretrained(MODEL, torch_dtype=torch.float16, variant="fp16", use_safetensors=True)
    p.to("cuda"); p.vae.enable_tiling()   # newer diffusers: tiling is on the VAE
    return p


def make(p, theme, seed, w, h, tag):
    import torch
    g = torch.Generator("cuda").manual_seed(seed)
    im = p(prompt=PROMPTS[theme], negative_prompt=NEG, width=w, height=h, num_inference_steps=32,
           guidance_scale=5.5, generator=g).images[0]
    base = OUT / f"{theme}-{seed}-{tag}"
    im.save(base.with_suffix(".png")); im.save(base.with_suffix(".webp"), quality=80, method=6)
    print("made", base.name, round(base.with_suffix(".webp").stat().st_size / 1024), "KB", flush=True)


def sheet():
    from PIL import Image, ImageDraw
    themes = list(PROMPTS); tw, th = 480, 270
    s = Image.new("RGB", (tw * 4 + 50, th * len(themes) + 10 * (len(themes) + 1)), "#111")
    d = ImageDraw.Draw(s)
    for r, t in enumerate(themes):
        for c, seed in enumerate(SEEDS):
            f = OUT / f"{t}-{seed}-wide.png"
            if f.exists():
                x, y = 10 + c * (tw + 10), 10 + r * (th + 10)
                s.paste(Image.open(f).resize((tw, th)), (x, y))
                d.rectangle((x, y, x + 150, y + 24), fill="#000"); d.text((x + 6, y + 6), f"{t} {c + 1}", fill="#fff")
    s.save(OUT / "sheet.jpg", quality=88); print("sheet", OUT / "sheet.jpg")


if __name__ == "__main__":
    mode = sys.argv[1]
    if mode == "sheet":
        sheet()
    elif mode == "wide":
        p = pipe()
        for t in (sys.argv[2:] or PROMPTS):
            for seed in SEEDS:
                make(p, t, seed, 1536, 864, "wide")
        sheet()
    elif mode == "phone":
        p = pipe(); make(p, sys.argv[2], int(sys.argv[3]), 864, 1536, "phone")
