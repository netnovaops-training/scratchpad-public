"""12-20 damage clone live: relax living.html living-damage.js + /home garden.js V + index meta w42 -> w43 (in place)."""
import os, re
def sub(p, pat, rep):
    f = open(p, "r+"); s = f.read(); s2, n = re.subn(pat, rep, s); assert n, (p, pat)
    f.seek(0); f.write(s2); f.truncate(); f.close(); print("bumped", p, n)
R = "/mnt/vault/media/screensaver/app/"
sub(R + "living.html", r"living/living-damage\.js\?v=\w+", "living/living-damage.js?v=20261220w43")
W = os.path.expanduser("~/nuc-homelab/web/public/wall/")
sub(W + "garden.js", r'const V = "\?v=20261220w42"', 'const V = "?v=20261220w43"')
sub(W + "index.html", r"garden\.js\?v=20261220w42", "garden.js?v=20261220w43")
