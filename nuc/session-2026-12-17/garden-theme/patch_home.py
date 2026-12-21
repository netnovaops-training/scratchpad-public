"""Patch wall/home.js + index.html for the Garden theme (2026-12-17). Each replacement must match exactly once."""
import sys, pathlib
src = pathlib.Path(sys.argv[1]); dst = pathlib.Path(sys.argv[2])
js = (src / "home.js").read_text(encoding="utf-8")
R = [
 ('const LIST = [["deep-space", "Deep Space"], ["horizon", "Horizon"], ["aurora", "Aurora"], ["grove", "Grove"]];',
  'const LIST = [["deep-space", "Deep Space"], ["horizon", "Horizon"], ["aurora", "Aurora"], ["grove", "Grove"], ["garden", "Garden"]];   // 12-17 Garden (garden.js)'),
 ('                 grove: ["#060b09", "#f1f5f0"] };',
  '                 grove: ["#060b09", "#f1f5f0"], garden: ["#a9d3ef", "#a9d3ef"] };'),
 ('      if (changed) {\n        lens.colors();',
  '      if (changed) {\n        if (window.HomeGarden) window.HomeGarden.on(t === "garden");\n        lens.colors();'),
 ('    const s0 = saved(); if (ok(s0)) st.apply(s0);',
  '    st.choose = (t) => { try { localStorage.setItem("home-theme", t); } catch (e) { /* private mode */ } st.apply(t); };\n'
  '    st.first = () => { if (window.HomeGarden) window.HomeGarden.picker({ saved: ok(saved()), choose: st.choose }); };   // 12-17 first visit: Space or Garden\n'
  '    const s0 = saved(); if (ok(s0)) st.apply(s0);'),
 ('        cards($("bento"), wxList()); rocks.all();',
  '        cards($("bento"), wxList()); rocks.all();\n'
  '        if (window.HomeGarden) { if (wx.data) window.HomeGarden.weather(wx.data.icon); window.HomeGarden.cards(); }'),
 ('    rocks.belt();  // 12-09: and drifting over them\n',
  '    rocks.belt();  // 12-09: and drifting over them\n    if (window.HomeGarden) window.HomeGarden.cards();   // 12-17 garden: flower photos in the cards\n    themes.first();\n'),
]
for a, b in R:
    n = js.count(a)
    if n != 1: sys.exit(f"home.js: {n} matches for: {a[:70]}")
    js = js.replace(a, b)
html = (src / "index.html").read_text(encoding="utf-8")
H = [
 ('<link rel="stylesheet" href="themes/grove.css?v=20261209m">',
  '<link rel="stylesheet" href="themes/grove.css?v=20261209m">\n<link rel="stylesheet" href="themes/garden.css?v=20261217a">'),
 ('<script src="home.js?v=20261210c1" defer></script>',
  '<script src="garden.js?v=20261217a" defer></script>\n<script src="home.js?v=20261217a" defer></script>'),
 ('<link rel="stylesheet" href="home.css?v=20261209n">', '<link rel="stylesheet" href="home.css?v=20261209n">'),
]
for a, b in H:
    n = html.count(a)
    if n != 1: sys.exit(f"index.html: {n} matches for: {a[:70]}")
    html = html.replace(a, b)
dst.mkdir(parents=True, exist_ok=True)
(dst / "home.js").write_text(js, encoding="utf-8", newline="\n")
(dst / "index.html").write_text(html, encoding="utf-8", newline="\n")
print("ok")
