"""12-20 reads cache live: relax living.html living-sky.js -> w47, /home garden.js V + index meta w46 -> w47 (in place)."""
import os, re
def sub(p, pat, rep):
    f = open(p, "r+"); s = f.read(); s2, n = re.subn(pat, rep, s); assert n, (p, pat)
    f.seek(0); f.write(s2); f.truncate(); f.close(); print("bumped", p, n)
sub("/mnt/vault/media/screensaver/app/living.html", r"living/living-lens\.js\?v=\w+", "living/living-lens.js?v=20261220w47")
sub("/mnt/vault/media/screensaver/app/living.html", r"living/living-sky\.js\?v=\w+", "living/living-sky.js?v=20261220w47")
W = os.path.expanduser("~/nuc-homelab/web/public/wall/")
sub(W + "garden.js", r'const V = "\?v=20261220w46"', 'const V = "?v=20261220w47"')
sub(W + "index.html", r"garden\.js\?v=20261220w46", "garden.js?v=20261220w47")
