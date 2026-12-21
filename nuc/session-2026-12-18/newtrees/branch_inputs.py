"""12-18 Jason "Can Google take away the white from middle right tree branches": the overhanging branches (keyed from
outpaint take 1) over flat green, per side, 16:9, for Gemini to clean. Usage: py -3.12 -I branch_inputs.py"""
from PIL import Image
P = "D:/scratchpad/nuc/session-2026-12-17/garden-scenes20/pond/layers/branches-sky-trees2-raw.png"
b = Image.open(P)
for name, (x0, x1) in {"bl": (0, 560), "br": (880, 1536)}.items():
    w = x1 - x0; h = round(w * 9 / 16)
    g = Image.new("RGBA", (w, h), (0, 255, 0, 255)); g.alpha_composite(b.crop((x0, 0, x1, h))); g.convert("RGB").save(f"in-{name}.png"); print(name, w, h)
