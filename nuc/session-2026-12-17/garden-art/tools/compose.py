"""Preview: lay tree and border cut-outs over a sky picture, like the header will in CSS."""
import sys
from PIL import Image
sky = Image.open(sys.argv[1]).convert("RGBA").resize((1536, 640))
W, H = sky.size
def put(path, h, x, bottom):
    im = Image.open(path).convert("RGBA")
    im = im.resize((int(im.width * h / im.height), h))
    sky.alpha_composite(im, (x, H - bottom - h))
put("cutout2/tree-dogwood.webp", 520, -60, 60)
put("cutout2/tree-maple.webp", 470, W - 330, 60)
b = Image.open("cutout2/border-hedge.webp").convert("RGBA")
b = b.resize((W + 80, int(b.height * (W + 80) / b.width)))
sky.alpha_composite(b, (-40, H - b.height))
sky.convert("RGB").save(sys.argv[2], quality=82)
