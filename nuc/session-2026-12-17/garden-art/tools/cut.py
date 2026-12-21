"""Cut every *.webp in /in to a transparent WebP in /out with rembg (isnet-general-use). Skips existing outputs."""
import pathlib
from rembg import remove, new_session
from PIL import Image
s = new_session("isnet-general-use")
for p in sorted(pathlib.Path("/in").glob("*.webp")):
    o = pathlib.Path("/out") / p.name
    if o.exists():
        continue
    im = remove(Image.open(p).convert("RGB"), session=s, post_process_mask=True)
    bb = im.getbbox()
    im = im.crop(bb) if bb else im
    im.save(o, "WEBP", quality=72, method=6)
    print(p.name, im.size, o.stat().st_size // 1024, "KB", flush=True)
