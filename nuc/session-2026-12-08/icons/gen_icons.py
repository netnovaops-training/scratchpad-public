"""gen_icons.py - one picture icon per /home card, from what the card IS (2026-12-08, Jason: "generate smart icons
on /home about the cards behind each item using my new model"). Model: SG161222/RealVisXL_V5.0 (downloaded 12-07,
fully local on the PC GPU), same venv + settings as session-2026-12-07/art/gen_art.py.
    C:/Users/USER/.venvs/cardart/Scripts/python.exe gen_icons.py OUT_DIR [SEEDS]
SEEDS (default 4) candidates per card, 1024x1024 WebP, fixed seeds (a rerun skips files that exist), manifest.jsonl,
then sheet.jpg (one row per card) for picking. Stop the ollama container first (it holds 8.8 of the 12 GB).
OUTCOME 2026-12-08: see README.md next to this file."""
import json
import pathlib
import sys

import torch
from diffusers import StableDiffusionXLPipeline
from PIL import Image, ImageDraw

MODEL = "SG161222/RealVisXL_V5.0"
# slug: (card name on /home, the object that says what it is)
CARDS = {
    "library": ("Library", "a neat stack of hardcover books with a reading lamp"),
    "garden": ("Garden Library", "a green seedling sprouting from an open book"),
    "us": ("For each other", "two coffee mugs side by side with a small heart of steam"),
    "reader": ("Reader", "an e-reader tablet with a ribbon bookmark"),
    "listen": ("Listen", "over-ear headphones resting on an open book"),
    "recipes": ("Recipes", "a copper cooking pot with steam and a wooden spoon"),
    "todo": ("To-do", "a clipboard with a checklist and a green tick"),
    "money": ("Money", "a leather wallet with coins and a small bar chart"),
    "receipts": ("Receipts", "a curled paper receipt with a magnifying glass"),
    "warranties": ("Warranties", "a shield with a luggage tag and a calendar"),
    "documents": ("Documents", "a manila file folder full of papers"),
    "pdf": ("PDF tools", "two paper pages joined by a big stapler"),
    "utilities": ("Utilities", "a red multi-tool pocket knife, opened"),
    "code": ("Code", "a small terminal screen glowing with code brackets"),
    "containers": ("Containers", "three stacked shipping containers in blue orange and green"),
    "android": ("Android", "a smartphone with a small friendly green robot beside it"),
    "engine": ("Engine Bay", "a chrome car engine block with glowing details"),
    "logs": ("Log history", "a magnifying glass over a scroll of paper"),
}
STYLE = ("single glossy 3D icon of {obj}, centered, isolated, soft studio light, subtle rim light, plain dark navy "
         "background, rounded app icon style, clean, high detail, product render")
NEG = ("text, letters, words, numbers, watermark, logo, signature, caption, frame, border, people, person, face, hands, "
       "lowres, blurry, cropped, cluttered background, multiple objects, jpeg artifacts, deformed")


def main():
    out = pathlib.Path(sys.argv[1])
    seeds = int(sys.argv[2]) if len(sys.argv) > 2 else 4
    out.mkdir(parents=True, exist_ok=True)
    pipe = StableDiffusionXLPipeline.from_pretrained(MODEL, torch_dtype=torch.float16, variant="fp16",
                                                     use_safetensors=True).to("cuda")
    pipe.vae.enable_slicing()
    pipe.set_progress_bar_config(disable=True)
    rows = []
    for ci, (slug, (name, obj)) in enumerate(CARDS.items()):
        row = []
        for k in range(seeds):
            f = out / f"{slug}-{k}.webp"
            if not f.exists():
                seed = 70000 + ci * 10 + k
                prompt = STYLE.format(obj=obj)
                g = torch.Generator("cuda").manual_seed(seed)
                im = pipe(prompt, negative_prompt=NEG, width=1024, height=1024, num_inference_steps=30,
                          guidance_scale=5.0, generator=g).images[0]
                im.save(f, quality=88)
                with open(out / "manifest.jsonl", "a", encoding="utf-8") as m:
                    m.write(json.dumps({"file": f.name, "card": name, "prompt": prompt, "seed": seed, "model": MODEL}) + "\n")
                print("made", f.name, flush=True)
            row.append(f)
        rows.append((name, row))
    t = 220
    sheet = Image.new("RGB", (160 + seeds * (t + 6), len(rows) * (t + 6) + 6), "#1b1b24")
    d = ImageDraw.Draw(sheet)
    for r, (name, fs) in enumerate(rows):
        d.text((8, r * (t + 6) + t // 2), name, fill="#ddd")
        for k, f in enumerate(fs):
            sheet.paste(Image.open(f).resize((t, t)), (160 + k * (t + 6), r * (t + 6) + 6))
    sheet.save(out / "sheet.jpg", quality=85)
    print("SHEET", out / "sheet.jpg")


if __name__ == "__main__":
    main()
