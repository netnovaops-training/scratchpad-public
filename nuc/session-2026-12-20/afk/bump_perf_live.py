"""12-20 perf live: relax living.html living-sky.js -> w44, /home garden.js V + index meta w43 -> w44 (in place)."""
import os, re
def sub(p, pat, rep):
    f = open(p, "r+"); s = f.read(); s2, n = re.subn(pat, rep, s); assert n, (p, pat)
    f.seek(0); f.write(s2); f.truncate(); f.close(); print("bumped", p, n)
sub("/mnt/vault/media/screensaver/app/living.html", r"living/living-sky\.js\?v=\w+", "living/living-sky.js?v=20261220w44")
W = os.path.expanduser("~/nuc-homelab/web/public/wall/")
sub(W + "garden.js", r'const V = "\?v=20261220w43"', 'const V = "?v=20261220w44"')
sub(W + "index.html", r"garden\.js\?v=20261220w43", "garden.js?v=20261220w44")
