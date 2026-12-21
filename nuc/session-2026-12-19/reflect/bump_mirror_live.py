"""12-19 mirror/jet/paws/frogs live: bump versions on relax living.html and /home garden.js + index meta (in place)."""
import os, re
def sub(p, pat, rep):
    f = open(p, "r+"); s = f.read(); s2, n = re.subn(pat, rep, s); assert n, (p, pat)
    f.seek(0); f.write(s2); f.truncate(); f.close(); print("bumped", p, n)
R = "/mnt/vault/media/screensaver/app/living.html"
sub(R, r"living-shader\.js\?v=\w+", "living-shader.js?v=20261219w38")
sub(R, r"living-sky\.js\?v=\w+", "living-sky.js?v=20261219w38")
W = os.path.expanduser("~/nuc-homelab/web/public/wall/")
sub(W + "garden.js", r'const V = "\?v=20261219w37"', 'const V = "?v=20261219w38"')
sub(W + "index.html", r"garden\.js\?v=20261219w37", "garden.js?v=20261219w38")
