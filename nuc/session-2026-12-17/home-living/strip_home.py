"""strip_home.py - 12-17: /home becomes the Living scene (Jason: "eliminate all the buttons ... just time of day").
Reads orig/home.js, writes new/home.js with the space/garden theme machinery removed:
theme picker + garden.js lazy load, rocks, starfield (constellations + eclipse), pause button, Space scene redirect,
city network polling. Each cut is an exact-text replace that must match once, so a changed source fails loudly."""
import re, sys
src = open("orig/home.js", encoding="utf-8").read()

def cut(a, b, repl=""):
    """Replace the text from marker a up to (not incl.) marker b; both must exist once."""
    global src
    i, j = src.find(a), src.find(b)
    assert i >= 0 and j > i and src.count(a) == 1, (a[:40], i, j)
    src = src[:i] + repl + src[j:]

def sub(a, b):
    global src
    assert src.count(a) == 1, a[:60]
    src = src.replace(a, b)

# scene redirect (scenes/space) and the "Space view" link
sub("""    const scene = d && Object.prototype.hasOwnProperty.call(SCENES, d.layout) ? d.layout : null;
    if (scene && !VIEW && !wantsList()) { location.replace(`scenes/${scene}/`); return; }
    const sv = $("scene-view");
    sv.hidden = !scene;
    if (scene) { sv.href = `scenes/${scene}/?view=scene`; sv.textContent = SCENES[scene]; }
""", "")
sub("""    themes.server = d.theme; themes.owner = d.role === "owner";
    themes.apply(themes.pick());
""", "")
sub("""    starfield.lines();
    if (document.documentElement.dataset.theme !== "garden") { rocks.all(); rocks.belt(); }   // 12-09 rocks; 12-17 not under Garden
    if (window.HomeGarden) window.HomeGarden.cards();   // 12-17 garden: flower photos in the cards
    themes.first();
""", "")
sub("""        cards($("bento"), wxList()); if (document.documentElement.dataset.theme !== "garden") rocks.all();
        if (window.HomeGarden) { if (wx.data) window.HomeGarden.weather(wx.data.icon); window.HomeGarden.cards(); }
""", """        cards($("bento"), wxList());
""")
sub("""    if (d.metrics === true && !city.netTimer) { city.net = true; city.netTimer = setInterval(cityNet, NET_EVERY); cityNet(); }
""", "")
sub("""    const now = window.HomeGarden ? window.HomeGarden.now() : new Date(), h = now.getHours();   // 12-17: preview time pin""",
    """    const now = new Date(), h = now.getHours();""")
cut("  /* scenes (2026-11-24): a \"layout\"", "  /* ---------- small builders ---------- */")
# starfield (constellations, eclipse, motion button) -> gone
cut("  /* ---------- stars (12-09, part 1/7", "  function awake() {")
# garden lazy load, themes, rocks -> gone
cut("  /* 12-17 speed: garden.js is fetched only", "  async function load() {")
cut("""  $("pause").addEventListener("click", () => {""", """  document.addEventListener("visibilitychange", () => { if (!document.hidden) load(); });""")
cut("  /* shooting stars (home.css .sky)", "  setInterval(tick, 15000);")
hdr = """/* 12-17 Living (Jason: "this theme replaces the older ones ... just time of day"): the page background is a Living
   Scene (living-home.js); no theme picker, pause or motion buttons. Space/Garden code removed (copies in the
   scratchpad home-living/orig). */
"""
open("new/home.js", "w", encoding="utf-8", newline="\n").write(hdr + src)
print(len(src.splitlines()), "lines")
