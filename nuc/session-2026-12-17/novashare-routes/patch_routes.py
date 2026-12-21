"""2026-12-17 Jason: "I also don't see the live data for novashare". On a phone the /routes table ran off the right
edge (min-width 620px), so the computer/container and Who columns were cut off. Phone: each row becomes a stacked card
with labels. Also: YouTube row now says songs go to the /yt list (no song downloads since 12-17)."""
import pathlib
p = pathlib.Path("gateway.py"); s = p.read_text()
a = '"send": "MeTube (mp3/mp4)",'
assert s.count(a) == 1
s = s.replace(a, '"send": "MeTube video (mp4); songs -> /yt list",', 1)
for old, lab in [("f\"<tr><td><span", None)]:
    pass
reps = [
    ("f\"<tr><td><span class='dot", "f\"<tr><td data-l='Share'><span class='dot"),
    ("</small></td><td>{html.escape(r['send'])}", "</small></td><td data-l='Sent to'>{html.escape(r['send'])}"),
    ("f\"<td>{html.escape(r['computer'])}", "f\"<td data-l='Computer, container'>{html.escape(r['computer'])}"),
    ("f\"<td>{html.escape(str(r['grant']))}</td></tr>\"", "f\"<td data-l='Who'>{html.escape(str(r['grant']))}</td></tr>\""),
]
for o, n in reps:
    assert s.count(o) == 1, o
    s = s.replace(o, n, 1)
c = '"a{color:var(--cyan)}" + ".foot{margin-top:14px}")'
assert s.count(c) == 1
s = s.replace(c, '"a{color:var(--cyan)}" + ".foot{margin-top:14px}"\n'
    '        "@media (max-width:700px){table{min-width:0}tr:first-child{display:none}tr{display:block;padding:10px 0;'
    'border-bottom:1px solid #2c2142}td{display:block;border:0;padding:4px 0}td[data-l]:not(:first-child)::before{'
    'content:attr(data-l);display:block;color:var(--dim);font-size:12px;font-weight:600}td:first-child{font-size:1.05rem}}")', 1)
p.write_text(s); print("ok")
