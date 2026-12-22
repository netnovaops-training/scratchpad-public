"""SAVER-12-21 (Print Dammit part 3): "Save paper and ink" with a before/after preview. Run on pat in ~/print-dammit.

- Dockerfile: pikepdf + COPY saver.py
- app.py: POST /api/saver {id, range} -> saver copy in thumbs/<id>/saver.pdf + pictures s<n>.jpg;
          GET /api/file/<id>/s<n>.jpg; /api/print {saver: true} prints the saver copy (only if made from the same pages)
- index.html: button under the page pictures, preview panel, "Print the saver copy" / "Keep the original"
Backups: ~/archive-pd/2026-12-21/*.before-saver
"""
import shutil
from pathlib import Path

H = Path.home() / "print-dammit"
B = Path.home() / "archive-pd/2026-12-21"
B.mkdir(parents=True, exist_ok=True)
for n in ("Dockerfile", "app.py", "static/index.html"):
    shutil.copy2(H / n, B / (Path(n).name + ".before-saver"))


def sub(text, old, new, count=1):
    assert text.count(old) == count, (old[:60], text.count(old))
    return text.replace(old, new)


# Dockerfile
p = H / "Dockerfile"
s = p.read_text()
s = sub(s, 'RUN pip install --no-cache-dir "pywebpush==2.*"',
        'RUN pip install --no-cache-dir "pywebpush==2.*"\n'
        '# pikepdf: "Save paper and ink" places trimmed pages onto fewer sheets (saver.py, 12-21)\n'
        'RUN pip install --no-cache-dir "pikepdf==10.*"')
s = sub(s, "howto.py /app/", "howto.py saver.py /app/")
p.write_text(s)

# app.py
p = H / "app.py"
s = p.read_text()
s = sub(s, "import find   # noqa: E402", "import saver   # noqa: E402  Save paper and ink (12-21, print-easier part 3)\nimport find   # noqa: E402")
s = sub(s, 'm = re.fullmatch(r"/api/file/([a-f0-9]{16})/(pages|p(\\d{1,3})\\.jpg)", path)   # THUMBS-12-21',
        'm = re.fullmatch(r"/api/file/([a-f0-9]{16})/(pages|([ps])(\\d{1,3})\\.jpg)", path)   # THUMBS/SAVER-12-21')
s = sub(s, 'f = THUMBS / it["id"] / f"p{int(m[3])}.jpg"', 'f = THUMBS / it["id"] / f"{m[3]}{int(m[4])}.jpg"')
s = sub(s, """        if path == "/api/nicer" and self.writable():
            return self.nicer(email)
""", """        if path == "/api/nicer" and self.writable():
            return self.nicer(email)
        if path == "/api/saver" and self.writable():   # SAVER-12-21
            return self.paper_saver(email)
""")
s = sub(s, """    def text_or_link(self, email):""", '''    def paper_saver(self, email):
        """POST /api/saver {id, range}: SAVER-12-21 a paper-saving copy of the picked pages + its pictures.
        The original is never changed; the copy only prints when she taps "Print the saver copy"."""
        try:
            req = json.loads(self.rfile.read(max(0, min(int(self.headers.get("Content-Length") or 0), 4096))) or b"{}")
        except ValueError:
            return self.send(400, {"error": "bad json"})
        it = next((x for x in load() if x["id"] == str(req.get("id", "")) and can_see(x, email)), None)
        if not it or it["ext"] != "pdf" or it["status"] == "converting":
            return self.send(404, {"error": "This one isn't ready yet."})
        rng = str(req.get("range") or "").strip()
        if rng and not PAGES.match(rng):
            return self.send(400, {"error": "Pages look like 1-3, 5"})
        pages = []
        for part in rng.replace(" ", "").split(","):
            if part:
                a, _, b = part.partition("-")
                pages += range(int(a), int(b or a) + 1)
        d = THUMBS / it["id"]
        d.mkdir(parents=True, exist_ok=True)
        lock = _thumb_locks.setdefault("saver-" + it["id"], threading.Lock())
        if not lock.acquire(blocking=False):
            return self.send(409, {"error": "Still working on it."})
        try:
            out = d / "saver.pdf"
            out.unlink(missing_ok=True)
            (d / "saver.json").unlink(missing_ok=True)
            for old in d.glob("s*.jpg"):
                old.unlink()
            try:
                r = saver.make(FILES / f"{it['id']}.pdf", pages[:200] or None, out, d / "tmp")
            except Exception as e:   # a broken PDF: say so plainly, keep the original
                print("saver failed", it["id"], repr(e)[:200], flush=True)
                r = {"ok": False, "msg": "Couldn't save paper on this one. Print it as it is."}
            if r.get("ok"):
                subprocess.run(["pdftoppm", "-jpeg", "-jpegopt", "quality=70", "-scale-to", "220", str(out),
                                str(d / "u")], capture_output=True, timeout=120)
                n = 0
                for jpg in sorted(d.glob("u-*.jpg"), key=lambda x: int(x.stem.split("-")[-1])):
                    n += 1
                    jpg.replace(d / f"s{n}.jpg")
                r["pics"] = n
                (d / "saver.json").write_text(json.dumps({"range": rng}))
            else:
                out.unlink(missing_ok=True)
            shutil.rmtree(d / "tmp", ignore_errors=True)
        finally:
            lock.release()
        self.send(200, r)

    def text_or_link(self, email):''')
s = sub(s, """            cmd = ["lp", "-h", "localhost", "-d", PRN, "-n", str(copies), "-t", it["name"]]
            if rng:
                cmd += ["-o", f"page-ranges={rng.replace(' ', '')}"]""",
        """            lp_rng = rng
            if req.get("saver"):   # SAVER-12-21: the saver copy, only if it was made from these same pages
                sf = THUMBS / it["id"] / "saver.pdf"
                try:
                    made = json.loads((THUMBS / it["id"] / "saver.json").read_text()).get("range")
                except (OSError, ValueError):
                    made = None
                if not sf.is_file() or made != rng:
                    return self.send(409, {"error": "Tap Save paper and ink again first."})
                f, lp_rng = sf, ""
            cmd = ["lp", "-h", "localhost", "-d", PRN, "-n", str(copies), "-t", it["name"]]
            if lp_rng:
                cmd += ["-o", f"page-ranges={lp_rng.replace(' ', '')}"]""")
if "\nimport shutil" not in s:
    s = sub(s, "import secrets\n", "import secrets\nimport shutil\n")
p.write_text(s)

# index.html
p = H / "static/index.html"
s = p.read_text()
s = sub(s, ".item .tp.off img{filter:grayscale(1)}", """.item .tp.off img{filter:grayscale(1)}
.item .saverbtn{width:100%;min-height:52px;margin-top:8px;font-size:18px}
.item .saver{margin-top:10px;padding:12px;border:2px dashed var(--bolt);border-radius:12px;display:flex;flex-direction:column;gap:10px}
.item .saver .smsg{margin:0;font-size:18px}
.item .saver h4{margin:0;font-size:16px}
.item .saver .tp{cursor:default}""")
s = sub(s, "const PICS = {}, SKIP = {};", "const PICS = {}, SKIP = {}, SAVER = {};   // SAVER-12-21: saver copy result per card")
s = sub(s, """      <img loading="lazy" decoding="async" src="/api/file/${id}/p${p.n}.jpg" alt=""><span>${skip.has(p.n) ? 'skip · ' : ''}${p.n}${p.blank ? ' · blank' : ''}</span></button>`).join('')}</div>`;""",
        """      <img loading="lazy" decoding="async" src="/api/file/${id}/p${p.n}.jpg" alt=""><span>${skip.has(p.n) ? 'skip · ' : ''}${p.n}${p.blank ? ' · blank' : ''}</span></button>`).join('')}</div>${saverHtml(id, on.length)}`;""")
s = sub(s, "function fillThumbs() {", """function saverHtml(id, n) {   // SAVER-12-21: button, then the before/after preview
  const r = SAVER[id];
  if (!r) return n >= 2 ? '<button type="button" class="go saverbtn">&#127795; Save paper and ink</button>' : '';
  if (r.busy) return '<button type="button" class="go saverbtn" disabled>&#127795; Working on it&hellip;</button>';
  if (!r.ok) return `<div class="saver" role="status"><p class="smsg">${esc(r.msg || 'Could not save paper on this one.')}</p></div>`;
  return `<div class="saver" role="region" aria-label="Paper saver preview">
    <p class="smsg" role="status"><b>${esc(r.msg)}</b></p><h4>After: the saver copy</h4>
    <div class="trow">${Array.from({length: r.pics || 0}, (_, i) => `<div class="tp"><img decoding="async" src="/api/file/${id}/s${i + 1}.jpg?v=${r.v}" alt="Saver page ${i + 1}"><span>${i + 1}</span></div>`).join('')}</div>
    <div class="two"><button type="button" class="go printsaver">&#128424; Print the saver copy</button>
      <button type="button" class="go keeporig">Keep the original</button></div></div>`;
}
function fillThumbs() {""")
s = sub(s, "  if (t.classList.contains('tp')) {   // THUMBS-12-21", "  if (t.classList.contains('tp') && t.tagName === 'BUTTON') {   // THUMBS-12-21 (saver tiles are divs)")
s = sub(s, """    const s = SKIP[id], n = +t.dataset.n; s.has(n) ? s.delete(n) : s.add(n); drawThumbs(card); return;
  }""", """    const s = SKIP[id], n = +t.dataset.n; s.has(n) ? s.delete(n) : s.add(n); delete SAVER[id]; drawThumbs(card); return;
  }
  if (t.classList.contains('saverbtn')) {   // SAVER-12-21: make the copy, show before/after; nothing prints yet
    SAVER[id] = {busy: true}; drawThumbs(card);
    const r = await fetch('/api/saver', {method:'POST', headers:{...H,'Content-Type':'application/json'},
      body: JSON.stringify({id, range: card.querySelector('.range').value})});
    const j = await r.json().catch(() => ({}));
    SAVER[id] = r.ok ? {...j, v: Date.now()} : {ok: false, msg: j.error || 'That did not work. Try again.'};
    const c = document.querySelector(`#queue .item[data-id="${id}"]`); if (c) drawThumbs(c);
    return;
  }
  if (t.classList.contains('keeporig')) { delete SAVER[id]; drawThumbs(card); toast('OK. The original prints as it is.'); return; }
  if (t.classList.contains('printsaver')) {
    const body = JSON.stringify({id, saver: true, range: card.querySelector('.range').value, copies: card.querySelector('.copies').value});
    const r = await fetch('/api/print', {method:'POST', headers:{...H,'Content-Type':'application/json'}, body});
    const j = await r.json().catch(() => ({}));
    toast(r.ok ? 'Saver copy sent to the printer' : (j.error || 'Did not print'));
    if (r.ok) delete SAVER[id];
    state(); return;
  }""")
p.write_text(s)
print("patched")
