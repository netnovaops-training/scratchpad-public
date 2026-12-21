"""gen_theme_cards.py - the /home app card pictures in each theme's colours (RealVisXL V5.0 img2img), 2026-12-09.

Jason 12-09: newer images for the themes; then "I would need mood for them": calm + 5 moods per card per theme
(23 x 6 x 3 = 414 pictures, ~5 s each at strength 0.5). Horizon keeps the current cadet set (it was made in Horizon's
colours); Deep Space, Aurora and Grove get their own. Source: the approved 768 px cadet renders
(session-2026-12-08/icons/out/preview/cadet85/<slug>.webp); low strength keeps each object and its shape, the prompt
moves the palette and backdrop. Output: out/themecards/<theme>/<slug>.webp at 160 px (same size/names as wall/icons/)
+ out/themecards/<theme>/sheet.jpg for review.
  python gen_theme_cards.py [theme ...]        (stop Ollama first)
"""
import sys
from pathlib import Path

ICONS = Path("D:/scratchpad/nuc/session-2026-12-08/icons")
sys.path.insert(0, str(ICONS))
import gen_preview as gp   # noqa: E402  (CARDS, EXTRAS, PICK, NEG_T, img2img pipeline; same settings as the cadet set)
import gen_moods as gm     # noqa: E402  (PICK = plain calm pick per card, MOODS leads, MOOD_STRENGTH)
import torch                # noqa: E402
from PIL import Image       # noqa: E402

SRC = ICONS / "out/preview/cadet85"
OUT = Path(__file__).with_name("out") / "themecards"
STRENGTH = 0.5
STYLE = ("single glossy 3D icon of {obj}, futuristic space cadet gear, sleek retro-futuristic sci-fi design, {pal}, "
         "rounded app icon style, centered, gentle studio light, high detail, product render")
PALETTE = {
    "deep-space": "matte black and graphite panels with glowing orange and gold accents and a faint purple rim light, "
                  "deep black space backdrop with a warm orange glow",
    "aurora": "white and frosted glass panels with glowing teal green and violet accents, dark polar night backdrop "
              "with soft green aurora light",
    "grove": "warm cream and walnut wood panels with brass and moss green accents, dark forest green backdrop with warm "
             "amber lantern glow",
    # Jason 12-09: beach, garden, sky, carnival + part 5's vacation and travel, full sets (calm + 5 moods).
    "beach": "sand beige and white panels with turquoise and coral accents, sunny tropical beach backdrop",
    "garden": "soft white and sage green panels with rose pink and leaf green accents, blooming garden backdrop",
    "sky": "white and sky blue panels with sunny yellow accents, bright blue sky with white clouds backdrop",
    "carnival": "glossy red and cream panels with gold trim and tiny string lights, festive evening carnival backdrop",
    "vacation": "warm teal and cream panels with sunset orange accents, calm lakeside sunset backdrop",
    "travel": "brushed silver and navy panels with passport stamp red accents, airplane window sky backdrop",
}


MOOD_SRC = ICONS / "out/preview/cadetmoods"
# Jason 12-09: "I want the cadet theme for the space themed items only". Cadet look: Deep Space, Aurora (night sky);
# Horizon keeps its existing cadet set. Grove and the 6 new themes start from the PLAIN calm icons (before the cadet
# pass: session-2026-12-08/icons/out/<slug>-<k>.webp, k from gen_moods.PICK) with no cadet words, and their moods are
# made from that themed calm picture with gen_moods' mood leads (the 12-08 lesson: mood words lead, strength ~0.8).
CADET = {"deep-space", "aurora"}
PLAIN_STYLE = ("single glossy 3D icon of {obj}, {pal}, rounded app icon style, centered, gentle studio light, "
               "high detail, product render")
PLAIN_MOOD = ("{lead}, single glossy 3D icon of {obj}, {pal}, centered, {bg}, rounded app icon style, high detail, "
              "product render")
PLAIN_STRENGTH = 0.55
MOODS = ("action", "drama", "celebration", "busy", "frantic")
REDO = {"todo-action": 1, "todo-drama": 1, "todo-celebration": 1, "todo-busy": 1, "todo-frantic": 2,
        "automations-busy": 1}   # = pick_cadet.py: the mood pictures Jason's set actually uses


def obj_of(slug, allc):
    """The object words for a card (Tickets is drawn as tickets, see session-2026-12-08 gen_preview tickets stage)."""
    if slug == "todo":
        return "a pair of admit-one tickets"
    return allc[slug][1] if slug in allc else slug


def main(themes):
    pipe = gp.img2img()
    allc = {**gp.CARDS, **gp.EXTRAS}
    for t in themes:
        d = OUT / t; d.mkdir(parents=True, exist_ok=True)
        thumbs = []
        if t not in CADET:
            thumbs = plain(pipe, allc, t, d)
            write_sheet(thumbs, d, t); continue
        for ci, slug in enumerate(gp.PICK):
            src = SRC / f"{slug}.webp"
            if not src.exists():
                print("no source for", slug, flush=True); continue
            f = d / f"{slug}.webp"
            if not f.exists():
                obj = obj_of(slug, allc)
                base = Image.open(src).convert("RGB").resize((768, 768), Image.LANCZOS)
                im = pipe(STYLE.format(obj=obj, pal=PALETTE[t]), image=base, strength=STRENGTH,
                          negative_prompt=gp.NEG_T, num_inference_steps=30, guidance_scale=5.5,
                          generator=torch.Generator("cuda").manual_seed(91000 + ci)).images[0]
                im.resize((160, 160), Image.LANCZOS).save(f, quality=86, method=6)
                im.save(d / f"{slug}-768.webp", quality=88)
                print("made", t, slug, flush=True)
            thumbs.append(Image.open(f).convert("RGB"))
            # Jason 12-09: "I would need mood for them": each mood from the approved cadet mood picture (same pick
            # as pick_cadet.py REDO), same low strength, so the mood scene stays and only the palette changes.
            for mi, mood in enumerate(MOODS):
                fm = d / f"{slug}-{mood}.webp"
                if fm.exists():
                    continue
                k = REDO.get(f"{slug}-{mood}", 0)
                msrc = MOOD_SRC / f"{slug}-{mood}-{k}.webp"
                if not msrc.exists():
                    msrc = MOOD_SRC / f"{slug}-{mood}-0.webp"
                if not msrc.exists():
                    print("no mood source", slug, mood, flush=True); continue
                base = Image.open(msrc).convert("RGB").resize((768, 768), Image.LANCZOS)
                im = pipe(STYLE.format(obj=obj_of(slug, allc), pal=PALETTE[t]), image=base, strength=STRENGTH,
                          negative_prompt=gp.NEG_T, num_inference_steps=30, guidance_scale=5.5,
                          generator=torch.Generator("cuda").manual_seed(92000 + ci * 10 + mi)).images[0]
                im.resize((160, 160), Image.LANCZOS).save(fm, quality=86, method=6)
                print("made", t, slug, mood, flush=True)
        write_sheet(thumbs, d, t)


def write_sheet(thumbs, d, t):
    """Contact sheet of the calm pictures, 8 per row, for Jason to review."""
    cols = 8; rows = (len(thumbs) + cols - 1) // cols
    s = Image.new("RGB", (cols * 170 + 10, rows * 170 + 10), "#111")
    for i, im in enumerate(thumbs):
        s.paste(im, (10 + (i % cols) * 170, 10 + (i // cols) * 170))
    s.save(d / "sheet.jpg", quality=88); print("sheet", t, flush=True)


def plain(pipe, allc, t, d):
    """Non-cadet theme: calm from the plain pick, then 5 moods from that themed calm (768 px kept for this)."""
    thumbs = []
    for ci, slug in enumerate(gp.PICK):
        k = gm.PICK.get(slug)
        src = ICONS / "out" / f"{slug}-{k}.webp"
        if k is None or not src.exists():
            print("no plain source for", slug, flush=True); continue
        obj = obj_of(slug, allc)
        f, f768 = d / f"{slug}.webp", d / f"{slug}-768.webp"
        if not f768.exists():
            base = Image.open(src).convert("RGB").resize((768, 768), Image.LANCZOS)
            im = pipe(PLAIN_STYLE.format(obj=obj, pal=PALETTE[t]), image=base, strength=PLAIN_STRENGTH,
                      negative_prompt=gp.NEG_T, num_inference_steps=30, guidance_scale=5.5,
                      generator=torch.Generator("cuda").manual_seed(93000 + ci)).images[0]
            im.resize((160, 160), Image.LANCZOS).save(f, quality=86, method=6)
            im.save(f768, quality=88)
            print("made", t, slug, flush=True)
        thumbs.append(Image.open(f).convert("RGB"))
        calm = Image.open(f768).convert("RGB")
        for mi, (mood, (lead, bg)) in enumerate(gm.MOODS.items()):
            fm = d / f"{slug}-{mood}.webp"
            if fm.exists():
                continue
            im = pipe(PLAIN_MOOD.format(lead=lead, obj=obj, pal=PALETTE[t], bg=bg), image=calm,
                      strength=gm.MOOD_STRENGTH.get(mood, 0.8), negative_prompt=gp.NEG_T, num_inference_steps=30,
                      guidance_scale=5.5, generator=torch.Generator("cuda").manual_seed(94000 + ci * 10 + mi)).images[0]
            im.resize((160, 160), Image.LANCZOS).save(fm, quality=86, method=6)
            print("made", t, slug, mood, flush=True)
    return thumbs


if __name__ == "__main__":
    main(sys.argv[1:] or list(PALETTE))
