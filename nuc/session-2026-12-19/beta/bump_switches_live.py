"""12-20 switches live: bump relax living.html (engine + add-ons) and /home garden.js V + index meta to w40 (in place)."""
import os, re
def sub(p, pat, rep):
    f = open(p, "r+"); s = f.read(); s2, n = re.subn(pat, rep, s); assert n, (p, pat)
    f.seek(0); f.write(s2); f.truncate(); f.close(); print("bumped", p, n)
R = "/mnt/vault/media/screensaver/app/living.html"
for js in ("living", "living-shader", "living-sky"):
    sub(R, js.replace("-", r"\-") + r"\.js\?v=\w+", js + ".js?v=20261220w40")
S = "/mnt/vault/media/screensaver/app/living-screen.js"   # the add-on loader call lives here, not in living.html
sub(S, r'Living\.addons\("living/", "\w+"\)', 'Living.addons("living/", "20261220w40")')
sub(R, r"living-screen\.js\?v=\w+", "living-screen.js?v=20261220w40")
W = os.path.expanduser("~/nuc-homelab/web/public/wall/")
sub(W + "garden.js", r'const V = "\?v=20261220w39"', 'const V = "?v=20261220w40"')
sub(W + "index.html", r"garden\.js\?v=20261220w39", "garden.js?v=20261220w40")
