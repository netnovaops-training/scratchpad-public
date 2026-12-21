"""12-19 Jason OK ("Yee"): rare-event captions live on /home + relax (+ afk branch copy). Run on the NUC after the
backup step; copies /tmp/living-notes.js, appends /tmp/notes.css to each living.css (once), registers the script,
adds relax's train caption, bumps versions. Edits in place (r+ / truncate)."""
import shutil

H = "/home/user/"
WALL, RELAX, AFK = H + "nuc-homelab/web/public/wall/", "/mnt/vault/media/screensaver/app/", H + "afk-wt-1218/"
BETA = WALL + "ivy-beta/app/"
css = open("/tmp/notes.css").read()


def ed(p, pairs):
    s = open(p, encoding="utf-8").read()
    for a, b in pairs:
        assert s.count(a) == 1, (p, a[:60])
        s = s.replace(a, b)
    with open(p, "r+", encoding="utf-8") as f:
        f.write(s); f.truncate()
    print("edited", p)


for d in (WALL + "living/", RELAX + "living/", AFK + "living/", BETA + "living/"):
    shutil.copy("/tmp/living-notes.js", d + "living-notes.js")
    c = d + "living.css"; s = open(c, encoding="utf-8").read()
    if ".lnote" not in s:
        with open(c, "a", encoding="utf-8") as f: f.write(css)
        print("css +", c)

ed(WALL + "garden.js", [('"living-damage.js", "living-lens.js"]', '"living-damage.js", "living-lens.js", "living-notes.js"]'),
                        ('const V = "?v=20261219w34"', 'const V = "?v=20261219w35"')])
ed(WALL + "index.html", [("garden.js?v=20261219w34", "garden.js?v=20261219w35")])
ed(RELAX + "living.html", [("living/living.css?v=20261219w29", "living/living.css?v=20261219w35"),
                           ('<script src="living/living-lens.js?v=20261219w34" defer></script>\n',
                            '<script src="living/living-lens.js?v=20261219w34" defer></script>\n<script src="living/living-notes.js?v=20261219w35" defer></script>\n')])
ed(RELAX + "screen.js", [("    src.start(0, 0, 40);\n  }\n  setInterval(trainTick, 15e3);",
                          "    src.start(0, 0, 40);\n    try { frame.contentWindow.Living?.note?.(\"A train passes in the distance\", \"train\", 50 * 60e3); } catch (e) { /* frame not ready */ }   // 12-19 caption (living-notes.js)\n  }\n  setInterval(trainTick, 15e3);")])
ed(RELAX + "index.html", [("screen.js?v=20261219w30", "screen.js?v=20261219w35")])
ed(BETA + "beta.html", [("living-notes.js?v=20261219d13", "living-notes.js?v=20261219d15")])
