"""12-19 add-on 2 (hanging cones/fruit + overhanging fruit branches) for the ivy beta: crop each picked master to its
alpha box, shrink, save WebP q80 into web/. Picked by eye from sheet.jpg: no items drawn on strings."""
from PIL import Image
import json, os
PICK = {"hang-cluster-of-acorns-on-an-oak-twig-s23": 240, "hang-two-pine-cones-hanging-from-a-pine-twig-s23": 240,
        "hang-red-apples-hanging-on-a-branch-s23": 240, "hang-crabapples-hanging-on-a-twig-s23": 240,
        "hang-ripe-persimmons-hanging-on-a-branch-s23": 240,
        "hang-honey-locust-pods-hanging-s23": 260, "hang-long-catalpa-bean-pods-hanging-s23": 280,  # Jason 12-19: "I wanted pods too"
        "hang-southern-magnolia-seed-pod-s11": 220,
        "overhang-apple-s11": 760, "overhang-pear-s11": 900}
os.makedirs("web", exist_ok=True); out = {}
for n, tall in PICK.items():
    im = Image.open(f"masters/{n}.webp").convert("RGBA"); im = im.crop(im.getchannel("A").point(lambda a: 255 if a > 8 else 0).getbbox())
    s = (tall / im.height) if n.startswith("hang") else (tall / im.width); im = im.resize((round(im.width * s), round(im.height * s)), Image.LANCZOS)
    im.save(f"web/{n}.webp", quality=80, method=6); out[n] = {"ar": round(im.width / im.height, 3), "kb": os.path.getsize(f"web/{n}.webp") // 1024}
print(json.dumps(out, indent=0))
