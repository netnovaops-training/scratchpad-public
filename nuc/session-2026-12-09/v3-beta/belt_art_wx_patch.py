"""belt_art_wx_patch.py - /home-beta, Jason 12-09 (run after make_beta.py + deco_patch.py):
  "Going through and over the cards too"           -> an asteroid belt: a few rocks drift across the apps section,
                                                      passing OVER the cards (pointer-events none, aria-hidden).
  "The weather needs to be in your IP address too" -> the home forecast stays, and when your IP's city is somewhere
                                                      else a second card "Weather where you are" sits beside it
                                                      (was: the IP city replaced home).
  "use my ai art as a subtle design"               -> each app tile's cadet picture also sits behind the tile, large,
                                                      faded and masked (the round picture stays).
Motion: the belt moves only while the apps section is on screen (data-awake), never under reduced motion or with the
page's "Motion off" button (html.still); then the rocks are hidden, not frozen over text. Transform-only animation.
Run: python belt_art_wx_patch.py <OUT dir>   (asserts every anchor; refuses to run twice)
"""
import sys
from pathlib import Path

OUT = Path(sys.argv[1])
css_p, js_p = OUT / "home.css", OUT / "home.js"
css, js = css_p.read_text(encoding="utf-8"), js_p.read_text(encoding="utf-8")
assert "rocks.belt()" not in js, "already patched"


def sub1(text, old, new, what):
    n = text.count(old)
    assert n == 1, f"{what}: expected 1 match, found {n}"
    return text.replace(old, new)


# ---- weather: home + where you are ---------------------------------------------------------------------------------
js = sub1(js, "  async function wxRefresh(force) {",
          """  function wxList() {   // 12-09 Jason: "the weather needs to be in your IP address too": home, plus where you are
    if (!wx.home) return [];
    if (!wx.data) return [wx.home];
    const here = dayFrom(wx.home, wx.data);
    if (here.home || !wx.data.place || wx.data.place === wx.home.title) return [here];   // at home: one card
    return [{ ...wx.home, home: true, id: "day-home" }, { ...here, id: "day-here" }];
  }
  async function wxRefresh(force) {""", "wxList")
js = sub1(js, "if (d && typeof d.temp === \"number\") { wx.data = d; cards($(\"bento\"), [dayFrom(wx.home, d)]); }",
          "if (d && typeof d.temp === \"number\") { wx.data = d; cards($(\"bento\"), wxList()); rocks.all(); }", "wx refresh")
js = sub1(js, "    cards($(\"bento\"), wx.data && wx.home ? [dayFrom(wx.home, wx.data)] : day);",
          "    cards($(\"bento\"), wx.home ? wxList() : day);", "render bento")

# ---- AI art behind each app tile -----------------------------------------------------------------------------------
js = sub1(js, "      im.onload = () => { g.replaceChildren(im); g.classList.add(\"art\"); };",
          "      im.onload = () => { g.replaceChildren(im); g.classList.add(\"art\");\n"
          "        a.style.setProperty(\"--art\", `url(\"${im.src}\")`); a.dataset.art = \"1\"; };   // 12-09: the picture, faded, behind the tile",
          "art onload")

# ---- the belt ------------------------------------------------------------------------------------------------------
js = sub1(js, "    return {\n      all() {",
          """    function belt() {   // 12-09: rocks drifting through and over the cards; built once, CSS moves them
      const sec = $("apps-sec");
      if (!sec || sec.querySelector(":scope > .belt")) return;
      const b = document.createElement("div"); b.className = "belt"; b.setAttribute("aria-hidden", "true");
      const r = rng(20261209);
      for (let i = 0; i < 5; i++) {
        const d = document.createElement("span"); d.className = "drift";
        d.style.setProperty("--y", (8 + i * 18 + r() * 8).toFixed(1) + "%");
        d.style.setProperty("--s", (30 + r() * 34).toFixed(0) + "px");
        d.style.setProperty("--dur", (42 + r() * 36).toFixed(0) + "s");
        d.style.setProperty("--del", "-" + (r() * 60).toFixed(0) + "s");
        d.style.setProperty("--dy", ((r() - .5) * 120).toFixed(0) + "px");
        d.style.setProperty("--rot", (r() < .5 ? -1 : 1) * (120 + r() * 240) + "deg");
        d.append(i === 3 ? planet(r) : asteroid(r)); b.append(d);
      }
      for (let i = 0; i < 3; i++) {   // comets (Jason: "comets and asteroids to go over the front of the cards")
        const c = document.createElement("span"); c.className = "comet";
        c.style.setProperty("--y", (4 + i * 30 + r() * 12).toFixed(1) + "%");
        c.style.setProperty("--len", (90 + r() * 70).toFixed(0) + "px");
        c.style.setProperty("--ang", (12 + r() * 16).toFixed(1) + "deg");
        c.style.setProperty("--cdur", (16 + r() * 14).toFixed(0) + "s");
        c.style.setProperty("--cdel", "-" + (r() * 20 + i * 6).toFixed(0) + "s");
        b.append(c);
      }
      sec.append(b);
    }
    return {
      belt,
      all() {""", "rocks return")
js = sub1(js, "    rocks.all();   // 12-09: asteroids + planets in the cards\n",
          "    rocks.all();   // 12-09: asteroids + planets in the cards\n    rocks.belt();  // 12-09: and drifting over them\n", "render belt hook")

css += """
/* ---------- 12-09: the AI art behind each app tile (faded), and the asteroid belt over the cards ---------- */
.app[data-art] .deco::before { content: ""; position: absolute; inset: 0; background: var(--art) center 30% / cover no-repeat;
  opacity: .16; filter: saturate(1.15);
  -webkit-mask-image: radial-gradient(130% 95% at 50% 25%, #000 25%, transparent 80%);
          mask-image: radial-gradient(130% 95% at 50% 25%, #000 25%, transparent 80%); }
@media (prefers-color-scheme: light) { .app[data-art] .deco::before { opacity: .12; } }
#apps-sec { position: relative; }
.belt { position: fixed; inset: 0; overflow: hidden; pointer-events: none; z-index: 4; }   /* the visible screen, while the apps are on it */
.belt .drift { position: absolute; left: 0; top: var(--y); width: var(--s); visibility: hidden; }
.belt .drift svg { display: block; width: 100%; height: auto; opacity: .75; }   /* review 12-09: text stays readable as they pass */
@keyframes drift { from { transform: translate(-12vw, 0) rotate(0deg); }
                   to   { transform: translate(108vw, var(--dy)) rotate(var(--rot)); } }
@media (prefers-reduced-motion: no-preference) {
  [data-awake="1"] .belt .drift, [data-awake="1"].belt .drift, #apps-sec[data-awake="1"] .belt .drift {
    visibility: visible; animation: drift var(--dur) linear var(--del) infinite; }
}
html.still .belt { display: none; }
/* comets: a head and a fading tail; most of each cycle they are off screen, so one crosses now and then */
.belt .comet { position: absolute; left: -12%; top: var(--y); width: var(--len); height: 2px; border-radius: 2px;
  transform-origin: right center; visibility: hidden;
  background: linear-gradient(90deg, transparent, color-mix(in oklab, var(--particle) 55%, transparent) 65%, #fff); }
.belt .comet::after { content: ""; position: absolute; right: -3px; top: -3px; width: 8px; height: 8px; border-radius: 50%;
  background: #fff; box-shadow: 0 0 8px 3px color-mix(in oklab, var(--particle) 80%, transparent); }
@keyframes comet { 0% { transform: rotate(var(--ang)) translateX(0); opacity: 0; } 2% { opacity: 1; }
  16% { transform: rotate(var(--ang)) translateX(135vw); opacity: 1; } 17%, 100% { transform: rotate(var(--ang)) translateX(135vw); opacity: 0; } }
@media (prefers-reduced-motion: no-preference) {
  #apps-sec[data-awake="1"] .belt .comet { visibility: visible; animation: comet var(--cdur) linear var(--cdel) infinite; }
}
/* UX check 12-09: header controls reach a 44px tap height (were 40 and 23) */
.top .btn { min-height: 2.75rem; }
.live-link { display: inline-flex; align-items: center; min-height: 2.75rem; padding-inline: .25rem; }
/* review 12-09: on a phone the four theme pills fit one row (name stays, dot shrinks, tap height stays 44px) */
@media (max-width: 480px) {
  .themes { gap: .3rem; flex-wrap: nowrap; }
  .themes legend { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); }   /* still read aloud */
  .tpill { padding: .25rem .5rem .25rem .3rem; gap: .3rem; font-size: .75rem; white-space: nowrap; }
  .tpill .sw { width: 1.125rem; height: 1.125rem; }
}
"""
css_p.write_text(css, encoding="utf-8", newline="\n")
js_p.write_text(js, encoding="utf-8", newline="\n")
print("belt + art + weather patched")
