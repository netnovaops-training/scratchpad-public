"""WAND-12-21 fix 2: stricter focus check in the wand worker (a blurry first piece was caught during the focus
ramp on the live test: floor 52 -> 90, steadier plateau, and not blurrier than the best focus seen lately).
Copies SRC/wandworker.js into static/ and bumps the wand cache string in index.html (wd1221 -> wd1222) so
phones fetch the new worker. Run: python3 patch_wand2.py [BASE=~/print-dammit] [SRC=/tmp/wand]"""
import os, shutil, sys
BASE = os.path.expanduser(sys.argv[1] if len(sys.argv) > 1 else "~/print-dammit")
SRC = sys.argv[2] if len(sys.argv) > 2 else "/tmp/wand"
p = os.path.join(BASE, "static", "index.html")
h = open(p, encoding="utf-8", newline="").read()
old = '<script src="/wand.js?v=wd1221"></script>'
if h.count(old) != 1:
    sys.exit("index.html: wand.js?v=wd1221 not found exactly once")
with open(p, "r+", encoding="utf-8", newline="") as fh:
    fh.seek(0); fh.write(h.replace(old, '<script src="/wand.js?v=wd1222"></script>')); fh.truncate()
shutil.copyfile(os.path.join(SRC, "wandworker.js"), os.path.join(BASE, "static", "wandworker.js"))
print("patched index.html (wd1222) + wandworker.js")
