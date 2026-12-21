"""2026-12-17 Jason: "i wanted the auto clipboard on that page" -- it was there but small at the bottom of the link
card. Auto button + its panel now sit at the TOP of the page (first thing under the title); Options stay in the
link form. Link card text updated: songs go on the /yt list, not downloaded; adult links from people without
private access are held for Jason."""
import pathlib
p = pathlib.Path("clip_auto.py"); s = p.read_text()
old = "  const bar = el('div', {class: 'clip-bar'}, btn, opts);\n  form.prepend(panel);\n  form.querySelector('.row').before(bar);"
assert s.count(old) == 1
new = ("  const top = el('section', {class: 'clip-top', 'aria-label': 'Auto link capture'},\n"
       "    el('div', {class: 'clip-head'}, el('p', {class: 'clip-say', text: 'Copied a link? Turn on Auto and Novashare offers it here when you open the page.'}), btn), panel);\n"
       "  const h1 = document.querySelector('.wrap > h1'); const anchor = h1 && h1.nextElementSibling;\n"
       "  (anchor ? anchor.after(top) : form.prepend(top));\n"
       "  const bar = el('div', {class: 'clip-bar'}, opts);\n  form.querySelector('.row').before(bar);")
s = s.replace(old, new, 1)
# panel "Send it" scrolls nothing now (it's at the top); keep. Hide the hint line once Auto is on.
s = s.replace("function paintBtn() {", "function paintBtn() { const say = document.querySelector('.clip-say'); if (say) say.textContent = on() ? 'Auto is on: a link you copy is offered here when you open Novashare.' : 'Copied a link? Turn on Auto and Novashare offers it here when you open the page.';", 1)
s = s.replace('CSS = r"""/* clip.css (clip_auto.py, 2026-12-17) */',
  'CSS = r"""/* clip.css (clip_auto.py, 2026-12-17) */\n'
  '.clip-top{border:1px solid rgba(180,140,255,.35);border-radius:.8rem;padding:.75rem 1rem;margin:0 0 1rem}\n'
  '.clip-head{display:flex;gap:.75rem;align-items:center;justify-content:space-between;flex-wrap:wrap}\n'
  '.clip-say{margin:0;flex:1 1 14rem}\n.clip-top .clip-panel{margin:.75rem 0 0}', 1)
p.write_text(s)
q = pathlib.Path("portal.py"); t = q.read_text()
o = ('''        yt_note = ("A video link (YouTube and most video sites) is downloaded as a video. Put <strong>mp3</strong> or "
                   "<strong>song</strong> in the note to keep only the sound, or <strong>private</strong> to keep it private. "
                   "Adult sites always go to private.")''')
assert t.count(o) == 1
t = t.replace(o, '''        yt_note = ("A video link (YouTube and most video sites) is downloaded as a video. A song link is not downloaded: "
                   "it goes on the song list. Choose Private under Options to keep a video private. "
                   "Adult sites always go to private.")''', 1)
q.write_text(t); print("ok")
