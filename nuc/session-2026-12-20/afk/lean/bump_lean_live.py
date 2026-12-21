"""12-20 lean live: relax living-screen.js add-on version w42 -> w45 (+ its own ?v in living.html), /home garden.js V +
index meta w44 -> w45 (in place)."""
import os, re
def sub(p, pat, rep):
    f = open(p, "r+"); s = f.read(); s2, n = re.subn(pat, rep, s); assert n, (p, pat)
    f.seek(0); f.write(s2); f.truncate(); f.close(); print("bumped", p, n)
A = "/mnt/vault/media/screensaver/app/"
sub(A + "living-screen.js", r'Living\.addons\("living/", "20261220w\d+"\)', 'Living.addons("living/", "20261220w45")')
sub(A + "living.html", r"living-screen\.js\?v=\w+", "living-screen.js?v=20261220w45")
W = os.path.expanduser("~/nuc-homelab/web/public/wall/")
sub(W + "garden.js", r'const V = "\?v=20261220w44"', 'const V = "?v=20261220w45"')
sub(W + "index.html", r"garden\.js\?v=20261220w44", "garden.js?v=20261220w45")
