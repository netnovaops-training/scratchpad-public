# AFK #7: Pollen in Choose weather (by season / none / low / high) -> &pollen= -> scene root data-pollen.
import os, re, shutil
APP = "/mnt/vault/media/screensaver/app/"; ARC = os.path.expanduser("~/archive/2026-12-19/pollen-pick/"); os.makedirs(ARC, exist_ok=True)
def patch(f, pairs):
    p = APP + f; s = open(p, encoding="utf-8").read()
    if "pollen" in s and "pPollen" in s or "q.get(\"pollen\")" in s: print("already", f); return
    for a, b in pairs:
        assert s.count(a) == 1, (f, a[:60], s.count(a)); s = s.replace(a, b)
    shutil.copy2(p, ARC + f)
    with open(p, "r+", encoding="utf-8", newline="\n") as fh: fh.write(s); fh.truncate()
    print("ok", f)
patch("index.html", [('<option>hurricane</option></select></label>',
  '<option>hurricane</option></select></label>\n        <label>Pollen <select id="pPollen"><option value="auto">by season</option><option value="none">none</option><option value="low">low</option><option value="high">high</option></select></label>')])
patch("screen.js", [
  ('time: "day", wx: "clear", group: "Theme mix",', 'time: "day", wx: "clear", pollen: "auto", group: "Theme mix",'),
  ('&wx=${encodeURIComponent(S.wx)}` : "");', '&wx=${encodeURIComponent(S.wx)}` + (S.pollen && S.pollen !== "auto" ? `&pollen=${encodeURIComponent(S.pollen)}` : "") : "");'),
  ('for (const id of ["pSeason", "pTime", "pWx"]) {\n      const key = { pSeason: "season", pTime: "time", pWx: "wx" }[id];',
   'for (const id of ["pSeason", "pTime", "pWx", "pPollen"]) {\n      const key = { pSeason: "season", pTime: "time", pWx: "wx", pPollen: "pollen" }[id];'),
  ('$(id).value = S[key];', '$(id).value = S[key] || "auto";')])
patch("living-screen.js", [('  if (PICK) box.dataset.weather = PICK[2];',
  '  if (PICK) box.dataset.weather = PICK[2];\n  if (/^(none|low|high)$/.test(q.get("pollen") || "")) box.dataset.pollen = q.get("pollen");   // 12-19 AFK #7: picked pollen')])
for f, names in (("index.html", ["screen.js"]), ("living.html", ["living-screen.js"])):
    p = APP + f; s = open(p).read()
    n = re.sub(r"(%s)\?v=\w+" % "|".join(map(re.escape, names)), lambda m: m.group(1) + "?v=20261219w30", s)
    with open(p, "r+") as fh: fh.write(n); fh.truncate()
    print("bumped", f, n != s)
