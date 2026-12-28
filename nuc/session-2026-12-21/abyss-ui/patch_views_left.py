"""patch_views_left.py (2026-12-21): a shareable link with max_views tells its viewer how many views are left."""
def rep(p, old, new):
    s = open(p).read()
    assert s.count(old) == 1, (p, old[:60])
    open(p, "w").write(s.replace(old, new))

rep("album.py", "    out.update(_mextra(a, g))\n    if g.get(\"pin\"):",
    "    out.update(_mextra(a, g))\n"
    "    if a.get(\"share\") is True and g.get(\"max_views\"):     # 2026-12-21 Disappearing view: say what is left\n"
    "        out[\"views_left\"] = max(0, g[\"max_views\"] - int(g.get(\"views\", 0)))\n"
    "    if g.get(\"pin\"):")
rep("static/sview.js",
    '       "It\'s " + what + ". You can open it again " + (info.until ? "until " + untilText(info.until) : "until the sender stops the link") + "."',
    '       (info.views_left != null   // 2026-12-21 Disappearing view: N views, no download\n'
    '         ? "It\'s " + what + ". It opens " + info.views_left + (info.views_left === 1 ? " more time" : " more times")\n'
    '           + (info.until ? ", until " + untilText(info.until) : "") + ", then it\'s gone."\n'
    '         : "It\'s " + what + ". You can open it again " + (info.until ? "until " + untilText(info.until) : "until the sender stops the link") + ".")')
print("ok")
