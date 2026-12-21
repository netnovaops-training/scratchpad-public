"""12-19 fruit live: bump add-on versions so /home and relax load the patched hang add-on (edit in place)."""
import os
def sub(p, a, b):
    f = open(p, "r+"); s = f.read()
    if b in s: f.close(); print("already", p); return
    assert a in s, (p, a); s = s.replace(a, b); f.seek(0); f.write(s); f.truncate(); f.close(); print("bumped", p)
R = "/mnt/vault/media/screensaver/app/"
sub(R + "living-screen.js", 'Living.addons("living/", "20261219w33")', 'Living.addons("living/", "20261219w37")')
sub(R + "living.html", "living-screen.js?v=20261219w33", "living-screen.js?v=20261219w37")
W = os.path.expanduser("~/nuc-homelab/web/public/wall/")
sub(W + "garden.js", 'const V = "?v=20261219w36"', 'const V = "?v=20261219w37"')
