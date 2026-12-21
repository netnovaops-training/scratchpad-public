"""gen_preview.py - PREVIEW ONLY picture sets for /home (2026-12-08, batch 6). Nothing here is deployed.

Jason: "Can tickets icon be redone to made to look like it tickets / Maybe give me a seperate redo of the images
to match a space theme / But just let me preview it".

    python gen_preview.py tickets OUT [SEEDS]   text-to-image: new calm Tickets icon (ticket stubs), OUT/tickets/
                                                calm-<k>.webp + calm_sheet.jpg. Pick one, then:
    TICKET_PICK=k python gen_preview.py ticketmoods OUT   img2img the 5 moods from calm-<k> (same MOODS as
                                                gen_moods.py), OUT/tickets/<mood>.webp + moods_sheet.jpg
    python gen_preview.py space OUT             img2img every picked calm picture (gen_moods.PICK) into a space
                                                scene at two strengths, OUT/space/<slug>-<s>.webp + space_sheet.jpg
Reruns skip files that exist. Stop the ollama container first. OUTCOME: see README-batch4.md.
"""
import os
import pathlib
import sys

import torch
from diffusers import StableDiffusionXLImg2ImgPipeline, StableDiffusionXLPipeline
from PIL import Image

from gen_icons import CARDS, MODEL, NEG, STYLE
from gen_moods import EXTRAS, MOOD_STRENGTH, MOOD_STYLE, MOODS, PICK, SIZE, STRENGTH, sheet

SRC = pathlib.Path(__file__).parent / "out"   # the calm candidates gen_icons / gen_moods made
# calm-0..3 used the first wording: SDXL printed garbled "TICKT" text on 3 of 4, so 4..7 ask for blank stubs.
# Jason 12-08: "The color theme should match the page" -> /home default theme "horizon" (home.css :root):
# background #07050d violet-black, accent #b388ff lavender, flare #ff8a3d orange.
# calm-0..3 used a first wording (golden/teal, pale backdrop, garbled "TICKT" text on 3 of 4): kept as the record.
TICKET_OBJ = ("two large blank overlapping paper admission ticket stubs, no printing, with a perforated tear edge, "
              "a punched round hole and one small embossed star, one soft lavender purple and one warm orange, "
              "filling the frame")
# calm-4..7: palette right but the backdrop came out light lavender and fake text stayed -> 8+ use STYLE_DARK.
PAGE_BG = "deep violet-black background with a faint lavender glow, warm orange rim light"
STYLE_PAGE = ("single glossy 3D icon of {obj}, centered, isolated, soft studio light, " + PAGE_BG +
              ", rounded app icon style, clean, high detail, product render")
STYLE_DARK = ("single glossy 3D icon of {obj}, centered, isolated on a pure near-black violet background, "
              "low key lighting, dark moody backdrop, warm orange rim light, faint lavender glow behind, "
              "rounded app icon style, clean, high detail, product render")
NEG_T = NEG + ", typography, words, numbers, barcode, printed text, light background, white background, pastel background"
SPACE_STYLE = ("single glossy 3D icon of {obj}, centered, floating in outer space, deep violet-black space "
               "background with tiny stars and a soft lavender purple nebula, warm orange glow from a distant star, "
               "rounded app icon style, high detail, product render")
CADET_STYLE = ("single glossy 3D icon of {obj}, redesigned as futuristic space cadet gear, sleek retro-futuristic "
               "sci-fi design, smooth lavender purple and white panels with warm orange accent details, soft pastel "
               "lavender purple backdrop, gentle studio light, rounded app icon style, clean, high detail, product render")
# 0.7 (out/preview/cadet) only recoloured the objects purple, nothing looked futuristic -> try 0.85 in cadet85/.
CADET_STRENGTH = float(__import__("os").environ.get("CADET_STRENGTH", "0.7"))
CADET_MOOD = ("{lead}, single glossy 3D icon of {obj}, futuristic space cadet gear, sleek retro-futuristic sci-fi "
              "design, lavender purple and white panels with orange accents, centered, {bg}, rounded app icon style, "
              "high detail, product render")
SPACE_STRENGTHS = (0.6, 0.72)   # low keeps the object exactly; high lets the backdrop take over more


def img2img():
    p = StableDiffusionXLImg2ImgPipeline.from_pretrained(MODEL, torch_dtype=torch.float16, variant="fp16",
                                                         use_safetensors=True).to("cuda")
    p.vae.enable_slicing()
    p.vae.enable_tiling()
    p.set_progress_bar_config(disable=True)
    return p


def tickets(out, seeds):
    d = out / "tickets"
    d.mkdir(parents=True, exist_ok=True)
    pipe = StableDiffusionXLPipeline.from_pretrained(MODEL, torch_dtype=torch.float16, variant="fp16",
                                                     use_safetensors=True).to("cuda")
    pipe.vae.enable_slicing()
    pipe.vae.enable_tiling()
    pipe.set_progress_bar_config(disable=True)
    fs = []
    for k in range(seeds):
        f = d / f"calm-{k}.webp"
        prompt = (STYLE if k < 4 else STYLE_PAGE if k < 8 else STYLE_DARK).format(obj=TICKET_OBJ)
        if not f.exists():
            im = pipe(prompt, negative_prompt=NEG if k < 8 else NEG_T, width=1024, height=1024,
                      num_inference_steps=30, guidance_scale=5.0,
                      generator=torch.Generator("cuda").manual_seed(73000 + k)).images[0]
            im.save(f, quality=88)
            print("made", f.name, flush=True)
        fs.append(f)
    sheet([("Tickets calm", fs)], d / "calm_sheet.jpg", seeds)


def ticketmoods(out, _seeds):
    d = out / "tickets"
    k0 = int(os.environ["TICKET_PICK"])
    base = Image.open(d / f"calm-{k0}.webp").convert("RGB").resize((SIZE, SIZE), Image.LANCZOS)
    pipe = img2img()
    fs = [d / f"calm-{k0}.webp"]
    for mi, (mood, (lead, bg)) in enumerate(MOODS.items()):
        f = d / f"{mood}.webp"
        if not f.exists():
            im = pipe(MOOD_STYLE.format(lead=lead, obj=TICKET_OBJ, bg=bg), image=base,
                      strength=MOOD_STRENGTH.get(mood, STRENGTH), negative_prompt=NEG, num_inference_steps=30,
                      guidance_scale=5.5, generator=torch.Generator("cuda").manual_seed(73100 + mi)).images[0]
            im.save(f, quality=88)
            print("made", f.name, flush=True)
        fs.append(f)
    sheet([("Tickets moods", fs)], d / "moods_sheet.jpg", len(fs))


def space(out, _seeds):
    d = out / "space"
    d.mkdir(parents=True, exist_ok=True)
    pipe = img2img()
    allc = {**CARDS, **EXTRAS}
    rows = []
    for ci, (slug, k0) in enumerate(PICK.items()):
        name, obj = allc[slug]
        src = SRC / f"{slug}-{k0}.webp"
        if slug == "todo" and (out / "tickets/pick.txt").exists():   # use the new ticket-stub icon when picked
            name, obj = "Tickets", TICKET_OBJ
            src = out / "tickets" / f"calm-{(out / 'tickets/pick.txt').read_text().strip()}.webp"
        base = Image.open(src).convert("RGB").resize((SIZE, SIZE), Image.LANCZOS)
        row = [src]
        for si, s in enumerate(SPACE_STRENGTHS):
            f = d / f"{slug}-{si}.webp"
            if not f.exists():
                im = pipe(SPACE_STYLE.format(obj=obj), image=base, strength=s, negative_prompt=NEG,
                          num_inference_steps=30, guidance_scale=5.5,
                          generator=torch.Generator("cuda").manual_seed(74000 + ci * 10 + si)).images[0]
                im.save(f, quality=88)
                print("made", f.name, flush=True)
            row.append(f)
        rows.append((name, row))
    sheet(rows, d / "space_sheet.jpg", 1 + len(SPACE_STRENGTHS))


def cadet(out, _seeds):
    # Jason 12-08 (on calm-5): "I like this style like a space cadet in the future". Every calm picture redrawn as
    # sleek future space-cadet gear on calm-5's soft lavender backdrop; Tickets = calm-5 itself. PREVIEW ONLY.
    d = out / ("cadet" if CADET_STRENGTH == 0.7 else f"cadet{round(CADET_STRENGTH * 100)}")
    d.mkdir(parents=True, exist_ok=True)
    pipe = img2img()
    allc = {**CARDS, **EXTRAS}
    rows = []
    for ci, (slug, k0) in enumerate(PICK.items()):
        name, obj = allc[slug]
        src = SRC / f"{slug}-{k0}.webp"
        f = d / f"{slug}.webp"
        if slug == "todo":
            name, src = "Tickets", out / "tickets/calm-5.webp"
            if not f.exists():
                Image.open(src).save(f, quality=88)
        elif not f.exists():
            base = Image.open(src).convert("RGB").resize((SIZE, SIZE), Image.LANCZOS)
            im = pipe(CADET_STYLE.format(obj=obj), image=base, strength=CADET_STRENGTH, negative_prompt=NEG_T,
                      num_inference_steps=30, guidance_scale=5.5,
                      generator=torch.Generator("cuda").manual_seed(75000 + ci)).images[0]
            im.save(f, quality=88)
            print("made", f.name, flush=True)
        rows.append((name, [src, f]))
    sheet(rows, d / "cadet_sheet.jpg", 2)


def cadetmoods(out, _seeds):
    # Jason 12-08 "Go" on the cadet85 set: the 5 moods per card, img2img from the cadet85 calm picture.
    # Mood lead + mood backdrop as gen_moods (status must still read), cadet look kept, NEG_T against fake text.
    # CM_STRENGTH overrides (seed-0 Tickets moods printed fake "TICKET" text at 0.8+, redone at 0.6).
    # Env CM_SEED=k makes OUT/cadetmoods/<slug>-<mood>-k (k>0 = redo of a bad pick), CM_ONLY=slug-mood,... limits.
    d = out / "cadetmoods"
    d.mkdir(parents=True, exist_ok=True)
    k = int(os.environ.get("CM_SEED", "0"))
    only = [x for x in os.environ.get("CM_ONLY", "").split(",") if x]
    pipe = img2img()
    allc = {**CARDS, **EXTRAS}
    for ci, slug in enumerate(PICK):
        name, obj = allc[slug]
        if slug == "todo":
            obj = TICKET_OBJ
        base = Image.open(out / "cadet85" / f"{slug}.webp").convert("RGB").resize((SIZE, SIZE), Image.LANCZOS)
        for mi, (mood, (lead, bg)) in enumerate(MOODS.items()):
            if only and f"{slug}-{mood}" not in only:
                continue
            f = d / f"{slug}-{mood}-{k}.webp"
            if f.exists():
                continue
            im = pipe(CADET_MOOD.format(lead=lead, obj=obj, bg=bg), image=base,
                      strength=float(os.environ.get("CM_STRENGTH", 0)) or MOOD_STRENGTH.get(mood, STRENGTH), negative_prompt=NEG_T, num_inference_steps=30,
                      guidance_scale=5.5, generator=torch.Generator("cuda").manual_seed(76000 + ci * 100 + mi * 10 + k)).images[0]
            im.save(f, quality=88)
            print("made", f.name, flush=True)


if __name__ == "__main__":
    stage, o = sys.argv[1], pathlib.Path(sys.argv[2])
    n = int(sys.argv[3]) if len(sys.argv) > 3 else 4
    o.mkdir(parents=True, exist_ok=True)
    {"tickets": tickets, "ticketmoods": ticketmoods, "space": space, "cadet": cadet, "cadetmoods": cadetmoods}[stage](o, n)
