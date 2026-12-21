"""12-20 dragonfly depth live: bump relax living.js and /home garden.js V + index meta to w39 (in place)."""
import os, re
def sub(p, pat, rep):
    f = open(p, "r+"); s = f.read(); s2, n = re.subn(pat, rep, s); assert n, (p, pat)
    f.seek(0); f.write(s2); f.truncate(); f.close(); print("bumped", p, n)
sub("/mnt/vault/media/screensaver/app/living.html", r"living\.js\?v=\w+", "living.js?v=20261220w39")
W = os.path.expanduser("~/nuc-homelab/web/public/wall/")
sub(W + "garden.js", r'const V = "\?v=20261219w38"', 'const V = "?v=20261220w39"')
sub(W + "index.html", r"garden\.js\?v=20261219w38", "garden.js?v=20261220w39")
