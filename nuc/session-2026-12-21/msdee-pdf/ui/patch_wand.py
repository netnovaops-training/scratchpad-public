"""WAND-12-21: add the "Wand scan" to Print Dammit (pat).

New files (copied from SRC): static/wandgrid.js, static/wand.js, static/wandworker.js.
Changes:
  find.py           serve /wand.js, /wandgrid.js, /wandworker.js (fixed static list)
  static/cam.js     window.pdCam: fresh() + page(canvas, quad, again) -> the normal flatten / rescan check / Use this page
                    flow; "Take it again" / "Add another page" go back to the wand when the page came from it
  static/index.html "Wand scan" chip next to "Scan with camera"; chip click ignores it; loads wandgrid.js + wand.js;
                    cache strings bumped (cam.js, find.css)
  static/find.css   #wand styles (from SRC/wand.css)
Run: python3 patch_wand.py [BASE=~/print-dammit] [SRC=/tmp/wand]. Stops without writing anything if an anchor is
missing or the patch is already in.
"""
import os, shutil, sys

BASE = os.path.expanduser(sys.argv[1] if len(sys.argv) > 1 else "~/print-dammit")
SRC = sys.argv[2] if len(sys.argv) > 2 else "/tmp/wand"
V = "wd1221"


def sub(text, old, new, name):
    if text.count(old) != 1:
        sys.exit(f"{name}: anchor found {text.count(old)} times, not 1: {old[:70]!r}")
    return text.replace(old, new)


def main():
    p = lambda *a: os.path.join(BASE, *a)
    files = {k: open(p(k), encoding="utf-8", newline="").read() for k in ("find.py", "static/cam.js", "static/index.html", "static/find.css")}
    if "wandchip" in files["static/index.html"] or "pdCam" in files["static/cam.js"]:
        sys.exit("already patched")
    f = files["find.py"]
    f = sub(f, 'if path in ("/find.js", "/find.css", "/snap.js", "/cam.js", "/guard.js"):',
            'if path in ("/find.js", "/find.css", "/snap.js", "/cam.js", "/guard.js", "/wand.js", "/wandgrid.js", "/wandworker.js"):   # WAND-12-21', "find.py")
    c = files["static/cam.js"]
    c = sub(c, '  const chip = $("#camchip"); if (chip) chip.onclick = () => { job = null; pages = 0; start(); };',
            '  let again = null;   // WAND-12-21: a finished page from the wand joins here; "Take it again" goes back to the wand\n'
            '  const chip = $("#camchip"); if (chip) chip.onclick = () => { job = null; pages = 0; again = null; start(); };\n'
            '  window.pdCam = {fresh() { job = null; pages = 0; }, page(c, q, a) { d.open || d.showModal(); stop(); again = a || null; frame = c;\n'
            '    shotQ = q || [{x: 0, y: 0}, {x: 1, y: 0}, {x: 1, y: 1}, {x: 0, y: 1}]; result(); }};', "cam.js")
    c = sub(c, '    else if (t.classList.contains("s2again") || t.classList.contains("s2next")) start();',
            '    else if (t.classList.contains("s2again") || t.classList.contains("s2next")) (again || start)();', "cam.js")
    h = files["static/index.html"]
    h = sub(h, '  <button class="chip" id="camchip">&#128247; Scan with camera</button>\n',
            '  <button class="chip" id="camchip">&#128247; Scan with camera</button>\n'
            '  <button class="chip" id="wandchip">&#129668; Wand scan</button>\n', "index.html")
    h = sub(h, "if (!c || c.id === 'camchip' || c.id === 'skillchip') return;",
            "if (!c || c.id === 'camchip' || c.id === 'wandchip' || c.id === 'skillchip') return;", "index.html")
    h = sub(h, '<script src="/cam.js?v=rw1221"></script>\n',
            f'<script src="/cam.js?v={V}"></script>\n<script src="/wandgrid.js?v={V}"></script>\n<script src="/wand.js?v={V}"></script>\n', "index.html")
    h = sub(h, '<link rel="stylesheet" href="/find.css?v=ab1221">', f'<link rel="stylesheet" href="/find.css?v={V}">', "index.html")
    css = files["static/find.css"].rstrip("\n") + "\n" + open(os.path.join(SRC, "wand.css"), encoding="utf-8", newline="").read()
    for k, v in (("find.py", f), ("static/cam.js", c), ("static/index.html", h), ("static/find.css", css)):
        with open(p(k), "r+", encoding="utf-8", newline="") as fh:   # edit in place (same file, same owner)
            fh.seek(0); fh.write(v); fh.truncate()
    for n in ("wandgrid.js", "wand.js", "wandworker.js"):
        shutil.copyfile(os.path.join(SRC, n), p("static", n))
    print("patched:", ", ".join(files), "+ new: wandgrid.js, wand.js, wandworker.js")


if __name__ == "__main__":
    main()
