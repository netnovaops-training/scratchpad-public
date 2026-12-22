"""GUARD-12-21: all printing through print_guard.py (only lp caller). Run on pat in ~/print-dammit."""
import re, shutil
from pathlib import Path
H = Path.home() / "print-dammit"; B = Path.home() / "archive-pd/2026-12-21"
for n in ("Dockerfile", "app.py", "camread.py", "find.py", "static/index.html", "static/find.js", "static/find.html", "static/cam.js"):
    shutil.copy2(H / n, B / (Path(n).name + ".before-guard"))
def sub(t, o, n):
    assert t.count(o) == 1, (o[:70], t.count(o)); return t.replace(o, n)
p = H / "Dockerfile"; s = p.read_text(); s = sub(s, "saver.py camread.py /app/", "saver.py camread.py print_guard.py /app/"); p.write_text(s)
# app.py
p = H / "app.py"; s = p.read_text()
s = sub(s, "import camread   # noqa: E402", "import print_guard   # noqa: E402  the only lp caller (12-21 runaway fix)\nimport camread   # noqa: E402")
a = s.index("            try:   # GUARD-12-21: a JPEG sent raw printed")
b = s.index("            save(q)\n        _printer[\"t\"] = 0")
s = s[:a] + '''            pp = req.get("per_page") if isinstance(req.get("per_page"), dict) and not req.get("saver") else None
            try:   # GUARD-12-21: real PDF only, exact pages, ask above 5 sheets, never above 20, runaway watcher
                res = print_guard.order(email, f, it["name"], rng=lp_rng, per_page=pp, copies=req.get("copies") or 1,
                                        confirm=str(req.get("confirm") or ""), ref=it["id"])
            except print_guard.Refused as e:
                return self.send(e.code, {"error": str(e), **e.extra})
            if not res.get("already_sent"):
                it.update(status="printing", job=res["job"], range=rng, copies=res["copies"],
                          printed_by=NAMES.get(email, email), sent=int(time.time()))
            resp = {**it, **res}
''' + s[b:]
s = sub(s, """            save(q)
        _printer["t"] = 0
        self.send(200, it)""", """            save(q)
        _printer["t"] = 0
        self.send(200, resp)""")
p.write_text(s)
# camread.py: save, then print through the guard; a confirm goes back to the sheet
p = H / "camread.py"; s = p.read_text()
a = s.index('    if req.get("print"):\n        try:\n            copies')
b = s.index('    job["saved"] = out\n')
s = s[:a] + '''    if req.get("print"):   # GUARD-12-21: same guard as every other print; a confirm is answered on the sheet
        import print_guard
        try:
            res = print_guard.order(email, app.FILES / f"{it['id']}.pdf", it["name"], copies=req.get("copies") or 1,
                                    ref=it["id"])
            with app.LOCK:
                q = app.load()
                x = next((y for y in q if y["id"] == it["id"]), None)
                if x is not None:
                    x.update(status="printing", job=res["job"], copies=res["copies"],
                             printed_by=app.NAMES.get(email, email), sent=int(time.time()))
                    app.save(q)
            out["printed"] = True
        except print_guard.Refused as e:
            out.update(printed=False, print_error=str(e), **e.extra)
''' + s[b:]
p.write_text(s)
# find.py
p = H / "find.py"; s = p.read_text()
s = sub(s, '''        r = subprocess.run(["lp", "-h", "localhost", "-d", printer, "-n", str(copies), "-t", f"paper {m[1]}", str(f)],
                           capture_output=True, text=True, timeout=30)
        h.send(200 if r.returncode == 0 else 502,
               {"ok": r.returncode == 0, "error": "" if r.returncode == 0 else "The printer didn't take it."})
        return True''', '''        import print_guard   # GUARD-12-21: the only lp caller
        try:
            res = print_guard.order(who, f, f"paper {m[1]}", copies=copies, confirm=str(body.get("confirm") or ""),
                                    ref=f"paper:{m[1]}")
        except print_guard.Refused as e:
            h.send(e.code, {"ok": False, "error": str(e), **e.extra})
            return True
        h.send(200, res)
        return True''')
p.write_text(s)
# client
p = H / "static/index.html"; s = p.read_text()
s = sub(s, '<script src="/cam.js?v=cam1221"></script>', '<script src="/guard.js?v=g1221"></script>\n<script src="/cam.js?v=cam1222"></script>')
s = sub(s, """    const body = JSON.stringify({id, saver: true, range: card.querySelector('.range').value, copies: card.querySelector('.copies').value});
    const r = await fetch('/api/print', {method:'POST', headers:{...H,'Content-Type':'application/json'}, body});
    const j = await r.json().catch(() => ({}));
    toast(r.ok ? 'Saver copy sent to the printer' : (j.error || 'Did not print'));""",
"""    const {ok: rok, j} = await window.pdPrint('/api/print', {id, saver: true, range: card.querySelector('.range').value, copies: card.querySelector('.copies').value});
    const r = {ok: rok};
    toast(rok ? (j.note || 'Saver copy sent to the printer') : (j.error || 'Did not print'));""")
s = sub(s, """    const body = JSON.stringify({id, range: card.querySelector('.range').value, copies: card.querySelector('.copies').value});
    const r = await fetch('/api/print', {method:'POST', headers:{...H,'Content-Type':'application/json'}, body});
    const j = await r.json().catch(() => ({}));
    toast(r.ok ? 'Sent to the printer' : (j.error || 'Did not print'));""",
"""    const {ok, j} = await window.pdPrint('/api/print', {id, range: card.querySelector('.range').value, copies: card.querySelector('.copies').value});
    toast(ok ? (j.note || `Sent to the printer: ${j.sheets} sheet${j.sheets === 1 ? '' : 's'}`) : (j.error || 'Did not print'));""")
p.write_text(s)
p = H / "static/find.html"; s = p.read_text()
s = sub(s, '<script src="/find.js?v=scope1221"></script>', '<script src="/guard.js?v=g1221"></script>\n<script src="/find.js?v=g1221"></script>')
p.write_text(s)
p = H / "static/find.js"; s = p.read_text()
s = sub(s, "        const r = await post(`/api/paper/${id}/print`, {copies: +b.dataset.n});",
        "        const g = await window.pdPrint(`/api/paper/${id}/print`, {copies: +b.dataset.n}), r = {...g.j, ok: g.ok};   // GUARD-12-21")
p.write_text(s)
p = H / "static/cam.js"; s = p.read_text()
s = sub(s, """      R.close(); toast(pr ? (j.printed ? "Saved and sent to the printer" : "Saved. The printer didn't take it; check the alerts.") : "Saved to your papers. It's at the top of the list.");""",
"""      R.close();
      if (pr && !j.printed && j.need_confirm) {   // GUARD-12-21: over 5 sheets, ask, then print the saved page
        const g = await window.pdPrint("/api/print", {id: j.id, copies: R.querySelector(".copies").value});
        toast(g.ok ? "Saved and sent to the printer" : "Saved to your papers. " + (g.j.error || "Nothing printed."));
      } else toast(pr ? (j.printed ? "Saved and sent to the printer" : "Saved to your papers. " + (j.print_error || "The printer didn't take it.")) : "Saved to your papers. It's at the top of the list.");""")
p.write_text(s)
for n in ("find.py",):   # find.py serves the static js files: add guard.js
    p = H / n; s = p.read_text()
    s = sub(s, 'if path in ("/find.js", "/find.css", "/snap.js", "/cam.js"):', 'if path in ("/find.js", "/find.css", "/snap.js", "/cam.js", "/guard.js"):')
    p.write_text(s)
print("patched")
