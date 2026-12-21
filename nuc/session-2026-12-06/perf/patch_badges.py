"""patch_badges.py - one-off: add the Lighthouse rocket to tickets_v2.badges() and a Speed chip to the case page."""
import pathlib

home = pathlib.Path.home()
p = home / "nuc-homelab/bin/tickets_v2.py"
s = p.read_text()
old = '''def badges(t):
    """Shield + bolt string for lists, e.g. '🔴⚡🟠'."""
    return SEC_BADGE[sec_level(t)] + PRI_BADGE[t["name"][:2]]'''
new = '''def badges(t):
    """Shield + bolt (+ rocket when the ticket's page has a Lighthouse score), e.g. '🔴⚡🟠🚀🟢93'.

    2026-12-07 (Jason: "put the badge on my tickets"): the rocket comes from tickets_perf (Chrome Lighthouse, signed
    out); empty for tickets whose Address is not a measured web page, so the old two-badge string is unchanged there.
    """
    import tickets_perf  # local import: tickets_perf only reads a JSON file, nothing imports back
    return SEC_BADGE[sec_level(t)] + PRI_BADGE[t["name"][:2]] + tickets_perf.badge(t)'''
assert s.count(old) == 1
p.write_text(s.replace(old, new))

p = home / "learning-src/case_page.py"
s = p.read_text()
reps = [
    ('''        "badges": {"sec": tv.sec_score(t), "pri": tv.pri_score(t)},\n''',
     '''        "badges": {"sec": tv.sec_score(t), "pri": tv.pri_score(t)},\n'''
     '''        "speed": tp.perf(t),   # 2026-12-07: Lighthouse (Chrome) scores of this ticket's page, or None\n'''),
    ("import tickets_v2 as tv  # noqa: E402\n",
     "import tickets_v2 as tv  # noqa: E402\nimport tickets_perf as tp  # noqa: E402\n"),
    ('''    chip("Parts",c.progress.done+"/"+c.progress.total));\n''',
     '''    chip("Parts",c.progress.done+"/"+c.progress.total));\n'''
     '''  if(c.speed){const s=c.speed,lcp=s.lcp_ms==null?"":" · LCP "+(s.lcp_ms/1000).toFixed(1)+" s";\n'''
     '''    m.append(chip("Speed (Lighthouse)",s.perf+"/100"+lcp+(s.signed_out_redirect?" · signed out: sign-in page":" · signed out")))}\n'''),
]
for a, b in reps:
    assert s.count(a) == 1, a[:40]
    s = s.replace(a, b)
p.write_text(s)
print("patched")
