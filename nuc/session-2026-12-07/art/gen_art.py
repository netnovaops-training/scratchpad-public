"""gen_art.py - card and background art for the ticket app (P2-UI-one-ticket-app-beta), local GPU, 2026-12-07.

Usage (venv C:/Users/USER/.venvs/cardart, after setup_art.sh printed SETUP-DONE):
  python gen_art.py test  OUT_DIR        10 images: 2 per style for cards + 2 backgrounds, plus sheet.jpg
  python gen_art.py cards OUT_DIR [N]    N card images (default 200), 1216x832
  python gen_art.py bg    OUT_DIR [N]    N backgrounds (default 50), 1344x768 then 2x Lanczos to 2688x1536
Model: SG161222/RealVisXL_V5.0 (SDXL fine-tune, OpenRAIL++), fp16, fully local; no network once cached.
Styles: industrial future realism, cyberpunk, deep space (spray + abstract dropped 12-07: weak in test 1).
Themes added 12-07: space, rockets, trucks, metal, buildings, aliens. Subjects follow the five card roles
(down = something broke, up = fixed, work = in progress, finish = done, sky = calm/idle). Seeds are fixed per index,
so a rerun skips files that exist and the same index always draws the same picture. manifest.jsonl records
prompt + seed per file. No text, no logos, no people's faces asked for (cards carry no words).
OUTCOME 2026-12-07: test 1 (sheet in test/) industrial + cyber strong, spray + abstract weak; test 2 = new themes.
"""
import json
import pathlib
import random
import sys

import torch
from diffusers import StableDiffusionXLPipeline
from PIL import Image

MODEL = "SG161222/RealVisXL_V5.0"
STYLES = {
    "industrial": "industrial future realism, weathered steel and concrete, sodium and cold LED light, volumetric haze, "
                  "photographic, 35mm, high detail",
    "cyber": "cyberpunk, wet streets at night, neon magenta and teal glow, reflections, rain, cinematic, high detail",
    "space": "cinematic deep space art, photoreal, nebula light, rim light, vast scale, high detail",
}
ROLES = {
    "down": ["a cracked server rack with sparks", "a broken pipe valve leaking steam", "a dark control panel with one red light",
             "a snapped cable bundle", "a stalled factory conveyor"],
    "up": ["a repaired relay glowing green", "a welded seam still hot", "a server rack with all lights steady",
           "a restarted turbine spinning", "a clean new circuit board"],
    "work": ["a robotic arm assembling parts", "scaffolding around a machine", "a workbench with tools and wires",
             "a drone inspecting pipes", "a crane lifting a steel beam"],
    "finish": ["a sealed shipping crate under a spotlight", "a finished engine on a stand", "a bridge lit at dusk",
               "a stack of polished metal plates", "an empty clean hangar"],
    "sky": ["a quiet rooftop with antennas at dawn", "clouds over a distant factory", "a calm harbor with cranes",
            "a radio tower against a gradient sky", "a solar field at sunset"],
}
BACKS = ["a wide empty industrial hall", "a city skyline of towers and pipes", "a long corridor of server racks",
         "a rain soaked street from above", "a spiral galaxy over a ringed planet", "a black hole bending starlight",
         "a rail yard at night", "a megacity of steel towers", "a desert with a lone antenna", "an alien planet horizon"]
# Added 2026-12-07 (Jason): space, rockets, trucks, metal, buildings, aliens. Mixed in with ROLES for cards.
THEMES = {
    "space": ["a ringed gas giant over a moon", "a black hole with a glowing accretion disk", "a spiral galaxy",
              "a nebula with newborn stars", "a red planet with dust storms"],
    "rockets": ["a rocket lifting off in fire and smoke", "a rocket on the launch pad at night",
                "a spaceship docking with a station", "a booster landing on its legs", "an orbital shipyard"],
    "trucks": ["a heavy armored truck on a wet road", "a mining hauler truck", "a futuristic semi truck at a depot",
               "a convoy of cargo trucks at dusk", "a rugged rover truck on rocky ground"],
    "metal": ["molten metal pouring in a foundry", "stacked steel beams", "a polished chrome engine block",
              "rusted iron gears", "sparks from a grinder on steel"],
    "buildings": ["a brutalist concrete tower", "a megastructure of steel and glass", "an old power station",
                  "a skyscraper under construction", "a fortified research base"],
    "aliens": ["a tall alien figure in silhouette", "an alien creature with glowing eyes", "an alien ship hovering",
               "an alien in a neon alley", "an alien landscape with strange plants"],
}
CARDS2 = {   # round 3 subjects (Jason 12-07: more art so the cards don't get stale), by card colour
    "down": ["a storm over a power plant", "a flooded data center", "a satellite burning up on reentry",
             "a cracked dam with water spraying", "a cargo ship in a violent storm"],
    "up": ["a robot arm repairing a satellite", "a lab bench with glowing instruments", "a repaired bridge lit at night",
           "a power plant restarting with lights coming on", "a data center glowing blue"],
    "work": ["a giant vault door", "a guarded research lab", "a satellite dish array at night",
             "a robot patrolling a corridor", "a fortified bunker in a mountain"],
    "finish": ["a ship sailing into sunrise", "a maglev train at speed", "a jet over the ocean",
               "a satellite unfolding its solar panels", "a long bridge at golden hour"],
    "sky": ["a desert observatory", "a calm ocean with an oil rig", "a lighthouse on a cliff",
            "an observatory under the milky way", "clouds over mountains with a radio antenna"],
}
NEG = ("text, letters, words, watermark, logo, signature, caption, frame, border, people, face, hands, lowres, blurry, "
       "jpeg artifacts, deformed, oversaturated")
NEG_ALIEN = NEG.replace("people, face, ", "")   # aliens need faces


def plan(kind, n):
    """Return a list of (name, prompt, seed, size) for a run; fixed seeds so reruns repeat."""
    out, styles = [], list(STYLES)
    if kind == "test":
        picks = [("space", 1, "space"), ("space", 2, "space"), ("space", 0, "space"), ("rockets", 0, "industrial"),
                 ("trucks", 2, "cyber"), ("metal", 0, "industrial"), ("buildings", 1, "cyber"),
                 ("aliens", 1, "cyber"), ("aliens", 0, "space"), ("aliens", 2, "industrial")]
        for i, (th, k, st) in enumerate(picks):
            out.append((f"test-card-{i:02d}-{st}-{th}", f"{THEMES[th][k]}, {STYLES[st]}", 3000 + i, (1216, 832)))
        return out
    if kind == "skyline":   # round 3 (12-07): one-colour skyline for the page bottom, thresholded to a mask later
        return [(f"skyline-{i}", "solid black silhouette of an industrial city skyline, towers, cranes, radio antennas, "
                 "a rocket on a launch pad, factory chimneys, flat vector shapes, pure white background, wide panorama, "
                 "high contrast, no shading", 40000 + i, (1536, 640)) for i in range(n)]
    if kind == "cards2":    # round 3 (12-07): new subjects so pools don't repeat, grouped by card colour (role)
        subs = [(r, x) for r in CARDS2 for x in CARDS2[r]]
        for i in range(n):
            st = styles[i % len(styles)]
            role, subj = subs[(i // len(styles)) % len(subs)]
            out.append((f"card2-{i:03d}-{st}-{role}", f"{subj}, {STYLES[st]}", 50000 + i, (1216, 832)))
        return out
    pool = [(r, x) for r in ROLES for x in ROLES[r]] + [(t, x) for t in THEMES for x in THEMES[t]]
    for i in range(n):
        st = styles[i % len(styles)]
        if kind == "cards":
            role, subj = pool[(i // len(styles)) % len(pool)]
            out.append((f"card-{i:03d}-{st}-{role}", f"{subj}, {STYLES[st]}", 10000 + i, (1216, 832)))
        else:
            subj = BACKS[(i // len(styles)) % len(BACKS)]
            out.append((f"bg-{i:03d}-{st}", f"{subj}, {STYLES[st]}, wide establishing shot, lots of empty space",
                        20000 + i, (1344, 768)))
    return out


def main():
    """Generate the planned images into OUT_DIR as WebP, skipping ones already made."""
    kind, out = sys.argv[1], pathlib.Path(sys.argv[2])
    n = int(sys.argv[3]) if len(sys.argv) > 3 else (200 if kind == "cards" else 50)
    out.mkdir(parents=True, exist_ok=True)
    pipe = StableDiffusionXLPipeline.from_pretrained(MODEL, torch_dtype=torch.float16, variant="fp16",
                                                     use_safetensors=True).to("cuda")
    pipe.vae.enable_slicing()
    pipe.set_progress_bar_config(disable=True)
    made = []
    for name, prompt, seed, (w, h) in plan(kind, n):
        f = out / f"{name}.webp"
        if f.exists():
            made.append(f)
            continue
        g = torch.Generator("cuda").manual_seed(seed)
        im = pipe(prompt, negative_prompt=NEG_ALIEN if "alien" in prompt else NEG, width=w, height=h, num_inference_steps=30, guidance_scale=5.0,
                  generator=g).images[0]
        if kind == "bg":
            im = im.resize((w * 2, h * 2), Image.LANCZOS)
        im.save(f, quality=84)
        with open(out / "manifest.jsonl", "a", encoding="utf-8") as m:
            m.write(json.dumps({"file": f.name, "prompt": prompt, "seed": seed, "model": MODEL}) + "\n")
        made.append(f)
        print("made", f.name, flush=True)
    if kind == "test":
        tw, th, cols = 400, 274, 4
        sheet = Image.new("RGB", (cols * (tw + 8) + 8, ((len(made) + cols - 1) // cols) * (th + 8) + 8), "#222")
        for i, f in enumerate(made):
            sheet.paste(Image.open(f).convert("RGB").resize((tw, th)), (8 + (i % cols) * (tw + 8), 8 + (i // cols) * (th + 8)))
        sheet.save(out / "sheet.jpg", quality=88)
    print("DONE", len(made))


if __name__ == "__main__":
    main()
