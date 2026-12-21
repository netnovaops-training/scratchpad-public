# 12-18 Jason: give every plant photo an alpha channel now (nothing cut out yet) so later edits start from an
# editable layer; lossless WebP so edits do not lose more quality. In place: write <name>.tmp, verify, then replace.
# libwebp drops an all-opaque alpha, so one corner pixel is 254 (invisible) to keep the channel in the file.
# Usage (in a python+pillow container): add_alpha.py <folder>...   re-runnable: files already RGBA are skipped.
import sys, os, pathlib
from PIL import Image
done = skip = bad = 0
for d in sys.argv[1:]:
    for f in sorted(pathlib.Path(d).glob("*.webp")):
        try:
            im = Image.open(f)
            if im.mode == "RGBA": skip += 1; continue
            icc, exif = im.info.get("icc_profile"), im.info.get("exif")
            rgba = im.convert("RGBA"); a = rgba.getchannel("A"); a.putpixel((0, 0), 254); rgba.putalpha(a)
            tmp = f.with_suffix(".tmp")
            kw = {"lossless": True, "quality": 100, "method": 4, "exact": True}
            if icc: kw["icc_profile"] = icc
            if exif: kw["exif"] = exif
            rgba.save(tmp, "WEBP", **kw)
            chk = Image.open(tmp); chk.load()
            assert chk.mode == "RGBA" and chk.size == im.size
            os.replace(tmp, f); done += 1
        except Exception as e:
            bad += 1; print("FAIL", f, e, flush=True)
print(f"alpha added {done}, already had it {skip}, failed {bad}")
