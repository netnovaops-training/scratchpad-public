"""12-20 water marks live: bump relax living.html living.js + living-screen.js add-on call, /home garden.js V +
index meta, w40 -> w41 (in place)."""
import os, re
def sub(p, pat, rep):
    f = open(p, "r+"); s = f.read(); s2, n = re.subn(pat, rep, s); assert n, (p, pat)
    f.seek(0); f.write(s2); f.truncate(); f.close(); print("bumped", p, n)
R = "/mnt/vault/media/screensaver/app/"
sub(R + "living.html", r"living/living\.js\?v=\w+", "living/living.js?v=20261220w41")
sub(R + "living-screen.js", r'Living\.addons\("living/", "\w+"\)', 'Living.addons("living/", "20261220w41")')
sub(R + "living.html", r"living-screen\.js\?v=\w+", "living-screen.js?v=20261220w41")
W = os.path.expanduser("~/nuc-homelab/web/public/wall/")
sub(W + "garden.js", r'const V = "\?v=20261220w40"', 'const V = "?v=20261220w41"')
sub(W + "index.html", r"garden\.js\?v=20261220w40", "garden.js?v=20261220w41")
