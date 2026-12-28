"""patch_nav_css.py (2026-12-21): Send · Albums · Sent nav on album.html + shares.html; How cards + stepper CSS."""
OLD_NAVS = {
    "album.html": '<a href="/new">New</a><a href="/album/" aria-current="page">Albums</a><a href="/shares">Shares</a>',
    "shares.html": '<a href="/new">New</a><a href="/album/">Albums</a><a href="/shares" aria-current="page">Shares</a>',
}
NEW_NAVS = {
    "album.html": '<a href="/new">Send</a><a href="/album/" aria-current="page">Albums</a><a href="/sent">Sent</a>',
    "shares.html": '<a href="/new">Send</a><a href="/album/">Albums</a><a href="/sent" aria-current="page">Sent</a>',
}
for p, old in OLD_NAVS.items():
    s = open(p).read()
    assert s.count(old) == 1, p
    open(p, "w").write(s.replace(old, NEW_NAVS[p]))

CSS = """
/* 2026-12-21 (P1-UI-abyss-novashare-simplify-memory-send): the How choice (how.js) - three big radio cards, one
   accent outline for the chosen one (no colour-only cue: aria-checked + a check mark), and the views stepper. */
.howpick{display:grid;gap:10px}
.howb{display:block;width:100%;text-align:left;min-height:56px;padding:14px 16px 14px 44px;position:relative;border-radius:14px;
  border:1px solid var(--edge);background:var(--card2);color:var(--ink);font:inherit;cursor:pointer;
  transition:border-color .15s ease,background-color .15s ease}
.howb::before{content:"";position:absolute;left:16px;top:18px;width:16px;height:16px;border-radius:50%;border:2px solid var(--edge)}
.howb[aria-checked=true]{border-color:var(--accent);background:color-mix(in srgb,var(--accent) 12%,var(--card2))}
.howb[aria-checked=true]::before{border-color:var(--accent);background:var(--accent);box-shadow:inset 0 0 0 3px var(--card2)}
.howb:focus-visible{outline:2px solid var(--ring);outline-offset:2px}
.howt{display:block;font-weight:700;font-size:1.02rem;line-height:1.25}
.howb small{margin-top:2px}
.views{margin-top:14px}
.stepper{display:flex;align-items:center;gap:12px}
.stepper button{min-width:48px;min-height:48px;font-size:1.3rem;line-height:1}
.stepper output{min-width:2ch;text-align:center;font-weight:700;font-size:1.3rem;font-variant-numeric:tabular-nums}
@media (prefers-reduced-motion:reduce){.howb{transition:none}}
"""
s = open("abyss.css").read()
if "P1-UI-abyss-novashare-simplify-memory-send" not in s:
    open("abyss.css", "a").write(CSS)
print("ok")
