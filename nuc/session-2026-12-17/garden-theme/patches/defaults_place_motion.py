"""12-17 (Jason: "do all those changes"): (1) the full-page Garden scene is the default (?g-layout=card or
localStorage g-layout=card for the old header-only look); (2) v2 pictures are live (?g-v2=0 = old set);
(3) a "Garden place" chooser beside the Garden picture choice: Auto (time zone) or a region, kept in this browser
(localStorage g-region); a chosen place also stops the Alaska rotation; (4) Motion: when the phone asks for less
motion the button now offers "Turn motion on" (localStorage home-motion=force, <html data-motion=force>), and the
critters honour it. Edits the LIVE files in place."""
import re
W = "/home/user/nuc-homelab/web/public/wall/"
def rw(p, f):
    s = open(W + p, encoding="utf-8").read(); n = f(s); assert n != s, p
    with open(W + p, "r+", encoding="utf-8") as h: h.seek(0); h.write(n); h.truncate()
def one(s, a, b):
    assert s.count(a) == 1, a[:70]; return s.replace(a, b)

def g(s):
    s = one(s, '''try { const q = new URLSearchParams(location.search).get("g-layout"); if (q) return q === "full"; return localStorage.getItem("g-layout") === "full"; }''',
               '''try { const q = new URLSearchParams(location.search).get("g-layout"); if (q) return q === "full"; return localStorage.getItem("g-layout") !== "card"; }   // 12-17 full is the default''')
    s = one(s, '''(Q.get("g-v2") ? "index-v2.json" : "index.json")''', '''(Q.get("g-v2") === "0" ? "index.json" : "index-v2.json")   /* 12-17 v2 live */''')
    s = one(s, '''  function region() {
    if (ZONES[Q.get("g-region")] || PIN_ONLY.includes(Q.get("g-region"))) return Q.get("g-region");
''', '''  // 12-17 Jason: "a location changer so others can move": a place chosen in the Garden place list (this browser)
  const PLACE_KEY = "g-region";
  function savedPlace() { let v = null; try { v = localStorage.getItem(PLACE_KEY); } catch (e) { /* private mode */ }
    return ZONES[v] || v === "alaska" ? v : null; }
  function region() {
    if (ZONES[Q.get("g-region")] || PIN_ONLY.includes(Q.get("g-region"))) return Q.get("g-region");
    if (savedPlace()) return savedPlace();
''')
    s = one(s, '''!Q.get("g-region") && blk % ALASKA_EVERY === 0''', '''!Q.get("g-region") && !savedPlace() && blk % ALASKA_EVERY === 0''')
    s = one(s, '''  const still = () => document.documentElement.classList.contains("still") || matchMedia("(prefers-reduced-motion: reduce)").matches;''',
               '''  const still = () => document.documentElement.classList.contains("still") ||
    (matchMedia("(prefers-reduced-motion: reduce)").matches && document.documentElement.dataset.motion !== "force");   // 12-17''')
    s = one(s, '''      themes.after(box);
    }''', '''      themes.after(box);
      // 12-17: Garden place: Auto (from the time zone) or a region, kept in this browser
      const pl = document.createElement("fieldset"); pl.id = "gplace"; pl.className = "gstyle gplace";
      const plg = document.createElement("legend"); plg.textContent = "Garden place"; pl.append(plg);
      const lab = document.createElement("label"); lab.className = "gplace-l";
      const sel = document.createElement("select"); sel.id = "gplace-sel";
      for (const [v, name] of [["", "Auto, from your time zone"], ["east", "East: New York"], ["north", "North: Chicago"],
                               ["south", "South: Arizona desert"], ["west", "West: California"],
                               ["rockies", "Rockies: Colorado"], ["alaska", "Alaska: Anchorage"]]) {
        const o = document.createElement("option"); o.value = v; o.textContent = name; sel.append(o);
      }
      sel.value = savedPlace() || "";
      sel.addEventListener("change", () => {
        try { if (sel.value) localStorage.setItem(PLACE_KEY, sel.value); else localStorage.removeItem(PLACE_KEY); } catch (e) { /* private mode */ }
        g.built = ""; scene(); cards(); seasonText();
      });
      const vis = document.createElement("span"); vis.className = "vh"; vis.textContent = "Garden place";
      lab.append(vis, sel); pl.append(lab); box.after(pl);
    }
    const plBox = document.getElementById("gplace"); if (plBox) plBox.hidden = !g.on;''')
    return s
rw("garden.js", g)

def h(s):
    s = one(s, '''    const sysStill = () => window.matchMedia("(prefers-reduced-motion: reduce)").matches;''',
               '''    // 12-17 Jason wants to see things move even when the phone asks for less: home-motion=force overrides the system
    const forced = () => { try { return localStorage.getItem("home-motion") === "force"; } catch (er) { return false; } };
    const sysStill = () => window.matchMedia("(prefers-reduced-motion: reduce)").matches && !forced();''')
    s = one(s, '''      b.setAttribute("aria-pressed", String(off)); b.disabled = sysStill();
      b.textContent = sysStill() ? "Motion off (system)" : off ? "Motion on" : "Motion off";''',
               '''      if (forced()) document.documentElement.dataset.motion = "force"; else delete document.documentElement.dataset.motion;
      b.setAttribute("aria-pressed", String(off)); b.disabled = false;
      b.textContent = sysStill() ? "Turn motion on" : off ? "Motion on" : "Motion off";''')
    s = one(s, '''    document.addEventListener("click", (e) => { if (!e.target.closest || !e.target.closest("#motion-btn") || sysStill()) return;
      try { localStorage.setItem("home-motion", userStill() ? "on" : "off"); } catch (er) { /* private mode */ } motionBtn(); });''',
               '''    document.addEventListener("click", (e) => { if (!e.target.closest || !e.target.closest("#motion-btn")) return;
      const sys = window.matchMedia("(prefers-reduced-motion: reduce)").matches;   // phone asks for less: force / back off
      try { localStorage.setItem("home-motion", sys ? (forced() ? "off" : "force") : userStill() ? "on" : "off"); } catch (er) { /* private mode */ }
      motionBtn(); if (window.HomeGarden && window.HomeGarden.critters) window.HomeGarden.critters(); });''')
    return s
rw("home.js", h)

def gexp(s):
    return one(s, "  window.HomeGarden = { on, weather, cards, picker, region, seasonLine, now: NOW };",
               "  window.HomeGarden = { on, weather, cards, picker, region, seasonLine, now: NOW, critters };")
rw("garden.js", gexp)

def css(s):
    return s + '''
/* 12-17 Garden place chooser (beside Garden picture) */
.gplace .gplace-l { display: block; }
.gplace select { font: inherit; color: var(--ink); background: var(--surface); border: 1px solid var(--line);
  border-radius: 10px; padding: 8px 10px; min-height: 44px; max-width: 100%; }
.gplace select:focus-visible { outline: 2px solid var(--accent); outline-offset: 2px; }
'''
rw("themes/garden.css", css)
def idx(s):
    s = re.sub(r"garden\\.js\\?v=\\w+", "garden.js?v=20261217k", s); s = re.sub(r"home\\.js\\?v=\\w+", "home.js?v=20261217i", s)
    return re.sub(r"themes/garden\\.css\\?v=\\w+", "themes/garden.css?v=20261217l", s)
rw("index.html", idx)
print("ok")
