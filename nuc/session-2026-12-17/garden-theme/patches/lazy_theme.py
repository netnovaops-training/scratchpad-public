"""12-17 speed (Jason: "force load first then theme chosen then load the other as lazy, only what is necessary"):
measured cold, phone, CPU x4: Space 123 KB / 33 requests, Garden 795 KB / 57 (flower photos behind EVERY card).
1 theme-boot.js (tiny, sync, in head): the saved theme is set before the first paint (no Horizon flash); for Garden or
  a first visit it preloads garden.js. 2 the 3 retired theme stylesheets go. 3 home.js loads garden.js only when Garden
  is chosen or the first-visit picker needs it; Space rocks are not built under Garden. 4 garden.js: flower photos only
  for cards within ~400px of the screen. Edits the LIVE files in place (another chat edits garden.js too)."""
import re
W = "/home/user/nuc-homelab/web/public/wall/"
def rw(p, f):
    s = open(W + p, encoding="utf-8").read(); n = f(s); assert n != s, p
    with open(W + p, "r+", encoding="utf-8") as h: h.seek(0); h.write(n); h.truncate()

open(W + "theme-boot.js", "w", encoding="utf-8").write('''/* theme-boot.js (2026-12-17): runs in <head> before the page paints. Sets the saved theme at once (no flash of the
   default colours) and, only when Garden is saved or nothing is saved yet (first-visit picker), starts fetching
   garden.js early. home.js loads garden.js itself when Garden is chosen later. Retired themes read as Deep Space. */
(function () {
  var t = null, old = { harbor: 1, ember: 1, horizon: 1, aurora: 1, grove: 1 };
  try { t = localStorage.getItem("home-theme"); } catch (e) { /* private mode */ }
  if (old[t]) t = "deep-space";
  if (t === "garden" || t === "deep-space") document.documentElement.setAttribute("data-theme", t);
  if (t !== "deep-space") {
    var m = document.querySelector('meta[name="garden-src"]');
    if (m) { var l = document.createElement("link"); l.rel = "preload"; l.as = "script"; l.href = m.content; document.head.appendChild(l); }
  }
})();
''')

def idx(s):
    v = re.search(r'garden\.js\?v=(\w+)', s).group(1)
    for t in ("horizon", "aurora", "grove"):
        s = re.sub(r'<link rel="stylesheet" href="themes/%s\.css\?v=\w+">\n' % t, "", s)
    s = s.replace('<html lang="en" data-theme="horizon">', '<html lang="en" data-theme="deep-space">')
    s = re.sub(r'<script src="garden\.js\?v=\w+" defer></script>\n', "", s)
    s = s.replace('<title>Home</title>\n', '<title>Home</title>\n<meta name="garden-src" content="garden.js?v=%s">\n'
                  '<script src="theme-boot.js?v=20261217a"></script>\n' % v)
    return s
rw("index.html", idx)

def home(s):
    a = '        if (window.HomeGarden) window.HomeGarden.on(t === "garden");\n'
    assert s.count(a) == 1
    s = s.replace(a, '        if (t === "garden") withGarden((G) => { G.on(true); if (wx.data) G.weather(wx.data.icon); });   // 12-17 lazy\n'
                     '        else { if (window.HomeGarden) window.HomeGarden.on(false); rocks.all(); rocks.belt(); }\n')
    a = '    st.first = () => { if (window.HomeGarden) window.HomeGarden.picker({ saved: ok(saved()), choose: st.choose }); };'
    assert s.count(a) == 1
    s = s.replace(a, '    st.first = () => { if (!ok(saved())) withGarden((G) => G.picker({ saved: false, choose: st.choose })); };')
    a = '    rocks.all();   // 12-09: asteroids + planets in the cards\n    rocks.belt();  // 12-09: and drifting over them\n'
    assert s.count(a) == 1
    s = s.replace(a, '    if (document.documentElement.dataset.theme !== "garden") { rocks.all(); rocks.belt(); }   // 12-09 rocks; 12-17 not under Garden\n')
    a = '        cards($("bento"), wxList()); rocks.all();\n'
    assert s.count(a) == 1
    s = s.replace(a, '        cards($("bento"), wxList()); if (document.documentElement.dataset.theme !== "garden") rocks.all();\n')
    a = '  /* ---------- themes (beta 12-09'
    assert s.count(a) == 1
    s = s.replace(a, '''  /* 12-17 speed: garden.js is fetched only when Garden is chosen or the first-visit picker needs it (theme-boot.js
     preloads it for saved-Garden visitors). Calls queue on one promise; a failed load leaves the plain palette. */
  let gardenP = null;
  function withGarden(fn) {
    if (window.HomeGarden) { fn(window.HomeGarden); return; }
    if (!gardenP) gardenP = new Promise((done) => {
      const m = document.querySelector('meta[name="garden-src"]'), sc = document.createElement("script");
      sc.src = m ? m.content : "garden.js"; sc.onload = done; sc.onerror = done; document.head.append(sc);
    });
    gardenP.then(() => { if (window.HomeGarden) fn(window.HomeGarden); });
  }

''' + a)
    return s
rw("home.js", home)

def garden(s):
    a = '''    list.forEach((c) => {
      if (!p.length) return;
      const f = p[i++ % p.length];
      c.style.setProperty("--gphoto", url(f)); c.classList.add("gphoto");
    });'''
    assert s.count(a) == 1
    s = s.replace(a, '''    list.forEach((c) => {
      if (!p.length) return;
      const u = url(p[i++ % p.length]);
      if (near && !c.classList.contains("gphoto")) { c.dataset.gp = u; near.observe(c); }   // 12-17 speed: only near the screen
      else c.style.setProperty("--gphoto", u), c.classList.add("gphoto");
    });''')
    a = '    if (!g.on || !g.man) { list.forEach((c) => { c.classList.remove("gphoto"); c.style.removeProperty("--gphoto"); }); return; }'
    assert s.count(a) == 1
    s = s.replace(a, '    if (!g.on || !g.man) { list.forEach((c) => { c.classList.remove("gphoto"); c.style.removeProperty("--gphoto"); delete c.dataset.gp; if (near) near.unobserve(c); }); return; }')
    a = '  function cards() {\n'
    s = s.replace(a, '''  // 12-17 speed: a card's flower photo is set when it comes within ~400px of the screen (cold Garden load was 795 KB)
  const near = "IntersectionObserver" in window ? new IntersectionObserver((es) => { for (const e of es) {
    if (!e.isIntersecting) continue; const c = e.target; near.unobserve(c);
    if (g.on && c.dataset.gp) { c.style.setProperty("--gphoto", c.dataset.gp); c.classList.add("gphoto"); delete c.dataset.gp; } } },
    { rootMargin: "400px 0px" }) : null;
''' + a, 1)
    return s
rw("garden.js", garden)
print("ok")
