"""gen_moods.py - mood versions of the /home card pictures (2026-12-08 batch 4, Jason: "Make more than one card
image and have different emotions like action drama"). The picture follows the card's status on /home:
calm = fine, action = needs a look, drama = not answering, celebration = just came back / ticket just closed.

Same model, venv and style as gen_icons.py. Two stages:
    python gen_moods.py extras OUT [SEEDS]  calm text-to-image for the 5 owner extras (Your page, Abyss, ...),
                                            files OUT/<slug>-<k>.webp, picked by hand into PICK below.
    python gen_moods.py moods OUT [SEEDS]   for every picked calm picture: SDXL img2img (strength STRENGTH) with a
                                            mood added to the prompt, so the object stays and only the mood changes.
                                            Files OUT/moods/<slug>-<mood>-<k>.webp + moods/sheet.jpg.
Reruns skip files that exist. Stop the ollama container first (it holds 8.8 of the 12 GB).
OUTCOME: see README-batch4.md next to this file."""
import json
import pathlib
import sys

import torch
from diffusers import StableDiffusionXLImg2ImgPipeline, StableDiffusionXLPipeline
from PIL import Image, ImageDraw

from gen_icons import CARDS, MODEL, NEG, STYLE

EXTRAS = {
    "home": ("Your page", "a small cosy house with a warm glowing window"),
    "abyss": ("Abyss", "a glowing eye inside a dark swirling portal"),
    "novashare": ("Novashare", "a paper plane flying over a small parcel"),
    "media": ("Media", "a film reel with a strip of film unrolling"),
    "automations": ("Automations", "three connected glowing nodes linked by curved wires"),
    # 12-09 P3-UI-start-page-buttons-tidy (Jason's picks): the 4 new owner cards
    "notes": ("Notes", "a closed notebook with a pen resting on it"),
    "secrets": ("Secrets", "a small round vault door with a keypad, no text, no numbers"),
    "files": ("Files", "an open filing drawer full of colourful folders"),
    "grab": ("Grab", "a mechanical claw grabber holding a square tile with a play button"),
}
# the chosen calm candidate per card: gen_icons out/ (18 cards, picked 12-08) + the extras (picked after stage 1)
PICK = {"library": 1, "garden": 3, "us": 2, "reader": 2, "listen": 0, "recipes": 2, "todo": 0, "money": 2,
        "receipts": 3, "warranties": 2, "documents": 0, "pdf": 3, "utilities": 0, "code": 1, "containers": 2,
        "android": 1, "engine": 2, "logs": 1,
        "home": 0, "abyss": 2, "novashare": 1, "media": 1, "automations": 1,
        "notes": 1, "secrets": 1, "files": 2, "grab": 1}   # 12-09 start-page buttons (picked for Jason, he was away)
# mood -> (words that LEAD the prompt, the background that replaces "plain dark navy"). Run 1 (strength 0.55, mood
# words at the end, navy background kept) gave 230 pictures that all looked calm: the mood must lead, the backdrop
# must change colour, and the strength must be about 0.8.
MOODS = {
    "action": ("action shot, dramatic tilted dutch angle, heavy motion blur streaks, speed lines, flying sparks",
               "electric blue and cyan energy background with light streaks"),
    "drama": ("dramatic cinematic scene, stormy, hard red-orange rim light, deep black shadows, swirling smoke",
              "dark crimson stormy background with lightning"),
    "celebration": ("celebration, exploding confetti and streamers, golden sparkles, joyful party light",
                    "warm golden glowing background with bokeh"),
    # Jason 12-08: "Maybe frantic and busy" -> busy = slow app, frantic = flapping up/down
    "busy": ("busy workload, surrounded by stacks of small paper notes and tiny gears, many small objects, crowded",
             "amber orange workshop background"),
    "frantic": ("frantic panic, shaking with motion lines, papers flying everywhere, flashing red warning lights",
                "chaotic flashing red and yellow alarm background"),
}
MOOD_STYLE = "{lead}, single glossy 3D icon of {obj}, centered, {bg}, rounded app icon style, high detail, product render"
STRENGTH = float(__import__("os").environ.get("MOOD_STRENGTH", "0.8"))
# test on 3 cards: busy and frantic still read as calm at 0.8, so they get a little more freedom
MOOD_STRENGTH = {"busy": 0.86, "frantic": 0.88}
ONLY = [s for s in __import__("os").environ.get("MOOD_ONLY", "").split(",") if s]   # test a few cards first
# 12-08: 1024 px img2img filled the 12 GB card (20 s per step, about 5 min an image); the tile is 160 px,
# so work at 768 px with VAE tiling.
SIZE = 768


def load():
    pipe = StableDiffusionXLPipeline.from_pretrained(MODEL, torch_dtype=torch.float16, variant="fp16",
                                                     use_safetensors=True).to("cuda")
    pipe.vae.enable_slicing()
    pipe.vae.enable_tiling()
    pipe.set_progress_bar_config(disable=True)
    return pipe


def log(out, **kw):
    with open(out / "manifest.jsonl", "a", encoding="utf-8") as m:
        m.write(json.dumps(kw) + "\n")


def sheet(rows, path, cols):
    t = 200
    s = Image.new("RGB", (190 + cols * (t + 6), len(rows) * (t + 6) + 6), "#1b1b24")
    d = ImageDraw.Draw(s)
    for r, (name, fs) in enumerate(rows):
        d.text((8, r * (t + 6) + t // 2), name, fill="#ddd")
        for k, f in enumerate(fs):
            s.paste(Image.open(f).convert("RGB").resize((t, t)), (190 + k * (t + 6), r * (t + 6) + 6))
    s.save(path, quality=85)
    print("SHEET", path, flush=True)


def extras(out, seeds):
    pipe = load()
    rows = []
    for ci, (slug, (name, obj)) in enumerate(EXTRAS.items()):
        row = []
        for k in range(seeds):
            f = out / f"{slug}-{k}.webp"
            if not f.exists():
                seed = 71000 + ci * 10 + k
                prompt = STYLE.format(obj=obj)
                im = pipe(prompt, negative_prompt=NEG, width=1024, height=1024, num_inference_steps=30,
                          guidance_scale=5.0, generator=torch.Generator("cuda").manual_seed(seed)).images[0]
                im.save(f, quality=88)
                log(out, file=f.name, card=name, prompt=prompt, seed=seed, model=MODEL)
                print("made", f.name, flush=True)
            row.append(f)
        rows.append((name, row))
    sheet(rows, out / "extras_sheet.jpg", seeds)


def moods(out, seeds):
    # 12-08: from_pipe(load()) ran at about 3 min an image (12 GB card full, spilling); load img2img directly.
    pipe = StableDiffusionXLImg2ImgPipeline.from_pretrained(MODEL, torch_dtype=torch.float16, variant="fp16",
                                                            use_safetensors=True).to("cuda")
    pipe.vae.enable_slicing()
    pipe.vae.enable_tiling()
    pipe.set_progress_bar_config(disable=True)
    md = out / "moods2"   # run 2 (moods/ = run 1, too faint, kept only as the record)
    md.mkdir(exist_ok=True)
    allc = {**CARDS, **EXTRAS}
    rows = []
    for ci, (slug, k0) in enumerate(PICK.items()):
        if ONLY and slug not in ONLY:
            continue
        name, obj = allc[slug]
        base = Image.open(out / f"{slug}-{k0}.webp").convert("RGB").resize((SIZE, SIZE), Image.LANCZOS)
        row = []
        for mi, (mood, add) in enumerate(MOODS.items()):
            for k in range(seeds):
                f = md / f"{slug}-{mood}-{k}.webp"
                if not f.exists():
                    seed = 72000 + ci * 100 + mi * 10 + k
                    prompt = MOOD_STYLE.format(lead=add[0], obj=obj, bg=add[1])
                    im = pipe(prompt, image=base, strength=MOOD_STRENGTH.get(mood, STRENGTH), negative_prompt=NEG, num_inference_steps=30,
                              guidance_scale=5.5, generator=torch.Generator("cuda").manual_seed(seed)).images[0]
                    im.save(f, quality=88)
                    log(md, file=f.name, card=name, mood=mood, prompt=prompt, seed=seed, base=f"{slug}-{k0}.webp",
                        strength=MOOD_STRENGTH.get(mood, STRENGTH), model=MODEL)
                    print("made", f.name, flush=True)
                row.append(f)
        rows.append((name, [out / f"{slug}-{k0}.webp"] + row))
    sheet(rows, md / "sheet.jpg", 1 + len(MOODS) * seeds)


if __name__ == "__main__":
    stage, o = sys.argv[1], pathlib.Path(sys.argv[2])
    n = int(sys.argv[3]) if len(sys.argv) > 3 else 2
    o.mkdir(parents=True, exist_ok=True)
    {"extras": extras, "moods": moods}[stage](o, n)
