"""patch_thumbs.py (2026-12-21, Part 2/6 "print easier"): tap-to-skip page pictures on each print card.
Server: GET /api/file/<id>/pages -> {"pages":[{"n":1,"blank":false},...]} and /api/file/<id>/p<n>.jpg (cached in
/data/thumbs/<id>/, made once by pdftoppm; same can_see() check as /api/file). Blank = under 0.5 % of pixels darker
than 235 in a 20 dpi grey picture (no Pillow in the image: the PGM bytes are counted directly). First 60 pages.
Client: a row of page pictures, all ticked except blank pages; tapping one skips it; the picks become the existing
"range" field, so /api/print and its lp page-ranges stay unchanged. Pictures are removed with the item."""
import pathlib

def edit(fn, pairs):
    p = pathlib.Path(fn)
    s = p.read_text()
    for a, b in pairs:
        assert s.count(a) == 1, (fn, a[:70])
        s = s.replace(a, b)
    p.write_text(s)

edit("app.py", [
    ('''def can_see(it, email):''', '''THUMBS = DATA / "thumbs"   # THUMBS-12-21: page pictures for the print card
_thumb_locks = {}


def page_pics(it):
    """Make (once) small page pictures + blank flags for a PDF item; None if not a PDF."""
    if it.get("ext") != "pdf":
        return None
    d = THUMBS / it["id"]
    info = d / "pages.json"
    if info.is_file():
        return json.loads(info.read_text())
    lock = _thumb_locks.setdefault(it["id"], threading.Lock())
    with lock:
        if info.is_file():
            return json.loads(info.read_text())
        f = FILES / f"{it['id']}.pdf"
        if not f.is_file():
            return None
        d.mkdir(parents=True, exist_ok=True)
        subprocess.run(["pdftoppm", "-jpeg", "-jpegopt", "quality=70", "-scale-to", "220", "-l", "60", str(f),
                        str(d / "t")], capture_output=True, timeout=120)
        subprocess.run(["pdftoppm", "-gray", "-r", "20", "-l", "60", str(f), str(d / "g")],
                       capture_output=True, timeout=120)
        pages = []
        for jpg in sorted(d.glob("t-*.jpg"), key=lambda x: int(x.stem.split("-")[-1])):
            n = int(jpg.stem.split("-")[-1])
            jpg.replace(d / f"p{n}.jpg")
            blank = False
            pgm = next(iter(d.glob(f"g-{n}.pgm")), None) or next(iter(d.glob(f"g-{n:02d}.pgm")), None) \\
                or next(iter(d.glob(f"g-{n:03d}.pgm")), None)
            if pgm:
                raw = pgm.read_bytes()
                m = re.match(rb"P5\\s+(\\d+)\\s+(\\d+)\\s+(\\d+)\\s", raw)
                if m:
                    px = raw[m.end():]
                    blank = sum(1 for b in px if b < 235) < 0.005 * max(1, len(px))
                pgm.unlink()
            pages.append({"n": n, "blank": blank})
        for left in d.glob("g-*.pgm"):
            left.unlink()
        out = {"pages": pages}
        info.write_text(json.dumps(out))
        return out


def can_see(it, email):'''),
    ('''        m = re.fullmatch(r"/api/file/([a-f0-9]{16})", path)
        if m:''', '''        m = re.fullmatch(r"/api/file/([a-f0-9]{16})/(pages|p(\\d{1,3})\\.jpg)", path)   # THUMBS-12-21
        if m:
            it = next((x for x in load() if x["id"] == m[1] and can_see(x, self.who())), None)
            info = page_pics(it) if it else None
            if info is None:
                return self.send(404, {"error": "no pictures"})
            if m[2] == "pages":
                return self.send(200, info)
            f = THUMBS / it["id"] / f"p{int(m[3])}.jpg"
            return self.send(200, f.read_bytes(), "image/jpeg") if f.is_file() else self.send(404, {"error": "gone"})
        m = re.fullmatch(r"/api/file/([a-f0-9]{16})", path)
        if m:'''),
    ('''                f.unlink(missing_ok=True)
                if it.get("orig"):''', '''                f.unlink(missing_ok=True)
                __import__("shutil").rmtree(THUMBS / it["id"], ignore_errors=True)   # THUMBS-12-21
                if it.get("orig"):'''),
])

edit("static/index.html", [
    ('''      <div class="printrow">
        <label class="pg">''', '''      <div class="thumbs" hidden></div>
      <div class="printrow">
        <label class="pg">'''),
    ('''    </div>`).join('') || '<p class="hint">Nothing waiting. Add something above.</p>';''',
     '''    </div>`).join('') || '<p class="hint">Nothing waiting. Add something above.</p>';
  fillThumbs();'''),
    ('''const OPEN = new Set();''', '''// THUMBS-12-21: page pictures; tap one to skip it. Picks become the "range" the Print button already sends.
const PICS = {}, SKIP = {};
function rangeOf(on) {
  const out = []; let a = null, b = null;
  for (const n of on) { if (a === null) { a = b = n; } else if (n === b + 1) { b = n; } else { out.push(a === b ? a : a + '-' + b); a = b = n; } }
  if (a !== null) out.push(a === b ? a : a + '-' + b);
  return out.join(',');
}
function drawThumbs(card) {
  const id = card.dataset.id, info = PICS[id], box = card.querySelector('.thumbs');
  if (!box || !info || !info.pages || info.pages.length < 2) return;
  const skip = SKIP[id] || (SKIP[id] = new Set(info.pages.filter(p => p.blank).map(p => p.n)));
  const on = info.pages.map(p => p.n).filter(n => !skip.has(n));
  box.innerHTML = `<div class="tnote">Printing <b>${on.length} of ${info.pages.length}</b> pages. Tap a page to skip it.</div>
    <div class="trow">${info.pages.map(p => `<button type="button" class="tp${skip.has(p.n) ? ' off' : ''}" data-n="${p.n}"
      aria-pressed="${!skip.has(p.n)}" aria-label="Page ${p.n}${p.blank ? ', blank' : ''}${skip.has(p.n) ? ', skipped' : ''}">
      <img loading="lazy" decoding="async" src="/api/file/${id}/p${p.n}.jpg" alt=""><span>${skip.has(p.n) ? 'skip · ' : ''}${p.n}${p.blank ? ' · blank' : ''}</span></button>`).join('')}</div>`;
  box.hidden = false;
  card.querySelector('.pg').hidden = true;
  card.querySelector('.range').value = on.length === info.pages.length ? '' : rangeOf(on);
  card.dataset.none = on.length ? '' : '1';
}
function fillThumbs() {
  document.querySelectorAll('#queue .item').forEach(card => {
    const id = card.dataset.id;
    if (PICS[id]) return drawThumbs(card);
    if (PICS[id] === null || card.querySelector('.pill.converting')) return;
    PICS[id] = null;
    fetch('/api/file/' + id + '/pages').then(r => r.ok ? r.json() : null).catch(() => null)
      .then(j => { if (j) { PICS[id] = j; const c = document.querySelector(`#queue .item[data-id="${id}"]`); if (c) drawThumbs(c); } });
  });
}
const OPEN = new Set();'''),
    ('''  const t = e.target.closest('button') || e.target;''', '''  const t = e.target.closest('button') || e.target;
  if (t.classList.contains('tp')) {   // THUMBS-12-21
    const s = SKIP[id], n = +t.dataset.n; s.has(n) ? s.delete(n) : s.add(n); drawThumbs(card); return;
  }'''),
    ('''  if (t.classList.contains('printbtn')) {   // CARD-12-21: was ".go", which also matched "Make it" (printed by mistake)
''', '''  if (t.classList.contains('printbtn')) {   // CARD-12-21: was ".go", which also matched "Make it" (printed by mistake)
    if (card.dataset.none === '1') { toast('Tap at least one page to print.'); return; }
'''),
    ('''.item>.del{margin-top:12px}''', '''.item>.del{margin-top:12px}
/* THUMBS-12-21 */
.item .thumbs{margin-block:0 12px}
.item .tnote{font-size:15px;color:var(--soft);margin-bottom:6px}
.item .trow{display:flex;gap:8px;overflow-x:auto;padding-bottom:6px;scroll-snap-type:x proximity}
.item .tp{flex:0 0 auto;width:88px;padding:4px;border:3px solid var(--bolt);border-radius:10px;background:var(--card);display:flex;flex-direction:column;align-items:center;gap:2px;font-size:13px;color:var(--ink);cursor:pointer;scroll-snap-align:start}
.item .tp img{width:74px;height:auto;aspect-ratio:8.5/11;object-fit:cover;display:block;border-radius:4px;background:#fff}
.item .tp.off{border-color:var(--line);opacity:.5}
.item .tp.off img{filter:grayscale(1)}'''),
])
print("ok")

# (after first look) page-wide label{display:flex} beat [hidden]: .item .pg[hidden],.item .thumbs[hidden]{display:none}
