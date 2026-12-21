"""12-17 /home spacing (Jason: "looks claustrophobic"). Run on the NUC in ~/nuc-homelab/web/public/wall.
1) index.html: the Theme picker moves into one "Theme and garden" disclosure inside the top bar (garden.js puts
   Garden picture + Garden place after #themes, so they land inside it too). 4 stacked panes -> 1 row.
2) home.css + garden.css: appended spacing block (bigger section and shelf gaps, roomier tiles), version bumps."""
import pathlib, re
W = pathlib.Path(".")
ix = W / "index.html"; s = ix.read_text()
old = '    <fieldset class="themes" id="themes"><legend>Theme</legend></fieldset>\n'
assert s.count(old) == 1
s = s.replace(old, "")
anchor = '<a class="dj" id="dj"'
i = s.index(anchor); j = s.index("</a>", i) + 4
s = s[:j] + ('\n      <details class="prefs" id="prefs"><summary class="btn">Theme and garden</summary>'
             '\n        <div class="prefs-body"><fieldset class="themes" id="themes"><legend>Theme</legend></fieldset></div>'
             '\n      </details>') + s[j:]
s = re.sub(r'home\.css\?v=\w+', 'home.css?v=20261217d', s)
s = re.sub(r'themes/garden\.css\?v=\w+', 'themes/garden.css?v=20261217z', s)
ix.write_text(s)

HOME = """
/* ---------- 12-17 breathing room (Jason: "looks claustrophobic"). One rule: the gap between groups is at least
   twice the gap inside one. Sections 56-72px apart, a heading 20px above its cards, shelves 36px apart, tiles 14px
   (phone) / 20px (desk) apart with 14-18px inside. The four stacked control panes became one bar with a
   "Theme and garden" disclosure (index.html #prefs). ---------- */
main { gap: clamp(56px, 6vw, 72px); padding-block: 36px 72px; }
.sec-h { margin-bottom: 20px; row-gap: .5rem; }
.shelf + .shelf { margin-top: 36px; }
.shelf h3 { margin-bottom: 14px; }
.bento { gap: 20px; }
.bar { margin-top: 1.5rem; gap: .75rem 1rem; }
.apps { grid-template-columns: repeat(auto-fill, minmax(min(100%, 13.5rem), 1fr)); gap: 20px; }
.app, .app.big { padding: 18px; gap: 10px; }
@media (max-width: 520px) {
  main { gap: 48px; padding-block: 28px 56px; }
  .apps { grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 14px; }
  .app, .app.big { padding: 14px; gap: 8px; }
  .bento { gap: 16px; }
}
.prefs { display: contents; }
.prefs > summary { list-style: none; }
.prefs > summary::-webkit-details-marker { display: none; }
.prefs > summary::after { content: ""; width: .45rem; height: .45rem; margin-inline-start: .15rem; border: solid currentColor;
  border-width: 0 1.5px 1.5px 0; transform: translateY(-2px) rotate(45deg); transition: transform .2s; }
.prefs[open] > summary::after { transform: translateY(1px) rotate(225deg); }
.prefs > summary:focus-visible { outline: 2px solid var(--accent); outline-offset: 2px; }
.prefs-body { flex-basis: 100%; display: grid; gap: 16px; justify-items: start; padding: 16px; border-radius: 16px;
  border: 1px solid var(--line); background: color-mix(in oklab, var(--surface) 85%, transparent); }
.prefs-body .themes, .prefs-body .gstyle { margin: 0; }
@media (max-width: 480px) {
  .prefs-body .themes legend { position: static; width: auto; height: auto; overflow: visible; clip-path: none; }
}
"""
GARDEN = """
/* 12-17 breathing room: Theme / Garden picture / Garden place now sit inside the one top-bar pane (#prefs), so they
   drop their own panes; the bar pane holds them. */
[data-theme="garden"] .bar { padding: .5rem .75rem; border-radius: 16px; }
[data-theme="garden"] .prefs-body { padding: 8px 4px 6px; border: 0; background: none; }
[data-theme="garden"] .prefs-body .themes, .prefs-body .gstyle { width: auto; padding: 0; background: none; }
[data-theme="garden"] .themes { margin-top: 0; }
[data-theme="garden"].gfull .sec-h { padding: .5rem 1rem; }
"""
for f, add in (("home.css", HOME), ("themes/garden.css", GARDEN)):
    p = W / f; t = p.read_text()
    if "12-17 breathing room" not in t: p.write_text(t + add)
print("ok")
