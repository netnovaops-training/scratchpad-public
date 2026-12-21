"""fontcheck.py URL OLD_FONTS NEW_FONTS - chars on the rendered page missing from the trimmed fonts, then
back-to-back shots (old fonts vs new fonts served to this browser only, motion frozen) + pixel diff."""
import sys, os
sys.path.insert(0, "D:/scratchpad/tools")
from playwright.sync_api import sync_playwright
from ticket_shot import sign_in
from fontTools.ttLib import TTFont
from PIL import Image, ImageChops
URL, OLD, NEW = sys.argv[1:4]
have = set.intersection(*[set(TTFont(os.path.join(NEW, f)).getBestCmap()) for f in os.listdir(NEW)])
def ctx(b, st, d, w):
    c = b.new_context(viewport={"width": w, "height": 900}, storage_state=st, reduced_motion="reduce")
    c.route("**/fonts/*.woff2", lambda r: r.fulfill(path=os.path.join(d, r.request.url.split("?")[0].rsplit("/", 1)[1]), content_type="font/woff2"))
    return c
with sync_playwright() as pw:
    b = pw.chromium.launch(); c0 = b.new_context(); p0 = c0.new_page(); sign_in(p0); st = c0.storage_state(); c0.close()
    c = ctx(b, st, NEW, 1366); p = c.new_page(); p.goto(URL, wait_until="load"); p.wait_for_timeout(3000)
    txt = p.evaluate("document.body.innerText + [...document.querySelectorAll('[title],[aria-label],input')].map(e=>(e.title||'')+(e.getAttribute('aria-label')||'')+(e.value||'')).join('')")
    miss = sorted({ch for ch in txt if ord(ch) > 31 and ord(ch) not in have and not ch.isspace()})
    print("chars on page:", len(set(txt)), "missing from trimmed fonts:", [f"U+{ord(x):04X} {x}" for x in miss]); c.close()
    for w in (390, 1366):
        ims = []
        for d in (OLD, NEW):
            c = ctx(b, st, d, w); p = c.new_page(); p.goto(URL, wait_until="load"); p.wait_for_timeout(3000)
            f = f"C:/tmp/tix/font-{'new' if d == NEW else 'old'}-{w}.png"; p.screenshot(path=f, animations="disabled"); ims.append(Image.open(f).convert("RGB")); c.close()
        diff = ImageChops.difference(*ims).convert("L").point(lambda v: 255 if v > 24 else 0)
        print(w, f"{100*diff.histogram()[255]/(ims[0].size[0]*ims[0].size[1]):.2f}% px differ")
        diff.save(f"C:/tmp/tix/font-diff-{w}.png")
    b.close()
