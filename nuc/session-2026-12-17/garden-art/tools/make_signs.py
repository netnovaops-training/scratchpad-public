"""Blank garden signs (Jason 12-17: inspirational, pet warning, camera / no trespassing). The model draws BLANK signs
(drawn letters come out garbled); tools/sign_text.py prints the words on them, so new sayings need no drawing."""
import json
WHITE = ("isolated on pure white background, single object centered, full object in frame, solid opaque object, "
         "clean sharp outline, studio product photo, front view, completely blank empty sign face with no text, photo of ")
NEG = "text, letters, words, writing, logo, symbols, scenery, background, grass, sky, cropped, several objects, cartoon, blurry"
ADD = {
 "sign-wood-stake": "a weathered wooden garden sign board on a wooden stake",
 "sign-wood-arrow": "a rustic wooden arrow sign on a post",
 "sign-slate": "a dark slate garden sign on a metal stake",
 "sign-metal-yard": "a white rectangular metal yard sign on a thin wire stake",
 "sign-metal-red": "a red rectangular metal warning sign on a metal post",
 "sign-oval-cream": "a cream painted oval wooden plaque sign on a short stake",
}
jobs = [{"out": f"signs/{n}~{k}.webp", "prompt": WHITE + d, "negative": NEG, "width": 1024, "height": 1024,
         "out_max": 1024, "seed": 83000 + 107 * k} for n, d in ADD.items() for k in range(3)]
json.dump(jobs, open("sign-jobs.json", "w"), indent=1); print(len(jobs))
