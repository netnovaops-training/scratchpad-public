"""12-20 water wind+tug live: bump relax living.html shader + living-screen.js add-on call, /home garden.js V +
index meta, w41 -> w42 (in place)."""
import os, re
def sub(p, pat, rep):
    f = open(p, "r+"); s = f.read(); s2, n = re.subn(pat, rep, s); assert n, (p, pat)
    f.seek(0); f.write(s2); f.truncate(); f.close(); print("bumped", p, n)
R = "/mnt/vault/media/screensaver/app/"
sub(R + "living.html", r"living/living-shader\.js\?v=\w+", "living/living-shader.js?v=20261220w42")
sub(R + "living-screen.js", r'Living\.addons\("living/", "\w+"\)', 'Living.addons("living/", "20261220w42")')
sub(R + "living.html", r"living-screen\.js\?v=\w+", "living-screen.js?v=20261220w42")
W = os.path.expanduser("~/nuc-homelab/web/public/wall/")
sub(W + "garden.js", r'const V = "\?v=20261220w41"', 'const V = "?v=20261220w42"')
sub(W + "index.html", r"garden\.js\?v=20261220w41", "garden.js?v=20261220w42")
