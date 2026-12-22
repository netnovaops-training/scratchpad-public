"""patch_photo.py (12-22, plan Part 4.4 rest): photo cards get "Whole picture / Fill the page" and "Copy picture".

Also fixes a bug found while building it: a PNG (pictures saved from a link are often PNG) was refused at print
("That kind of file can't go to the printer"), because the guard only turned JPEGs into a page. Now PNG/WebP/GIF are
re-encoded to JPEG with Pillow (pixel cap 40 MP) before photo_pdf.
- print_guard.py: photo_pdf(img, out, fill=False): fill = cover the Letter page edge to edge, the overflow clipped.
  order(..., fill=False) passes it on; the photo PDF cache name carries the mode.
- app.py /api/print: fill=bool(req.get("fill")).
- index.html: image cards show the two choices (remembered per card across list refreshes) and Copy picture
  (clipboard as PNG; phones without image clipboard are told to use Share).
Run on pat: python3 /tmp/patch_photo.py   (backups in ~/archive-pd/2026-12-22/)
"""
import shutil
from pathlib import Path

PD = Path.home() / "print-dammit"
BK = Path.home() / "archive-pd/2026-12-22"
BK.mkdir(parents=True, exist_ok=True)


def sub(text, old, new, n=1):
    assert text.count(old) == n, (old[:70], text.count(old))
    return text.replace(old, new)


# --- print_guard.py
g = PD / "print_guard.py"
shutil.copy2(g, BK / "print_guard.py.before-photo")
t = g.read_text(encoding="utf-8")
assert "FILL-12-22" not in t
t = sub(t, '''def photo_pdf(img, out):
    """A JPEG as one Letter page, fit inside 0.25 in margins, centred. Returns out."""''',
'''def photo_pdf(img, out, fill=False):
    """A JPEG as one Letter page, fit inside 0.25 in margins, centred; fill=True covers the page, edges cut off.
    FILL-12-22. Returns out."""''')
t = sub(t, '''    s = min((pw - 36) / w, (ph - 36) / h)''',
'''    s = max(pw / w, ph / h) if fill else min((pw - 36) / w, (ph - 36) / h)''')
t = sub(t, '''f"q {turn}{dw:.2f} 0 0 {dh:.2f} {x:.2f} {y:.2f} cm /Im0 Do Q"''',
'''f"q {turn}{'0 0 %d %d re W n ' % (pw, ph) if fill else ''}{dw:.2f} 0 0 {dh:.2f} {x:.2f} {y:.2f} cm /Im0 Do Q"''')
t = sub(t, '''def order(who, src, name, rng="", per_page=None, copies=1, confirm="", ref=""):''',
'''def as_jpeg(src, out):
    """PNG / WebP / GIF -> RGB JPEG (first frame), so photo_pdf can place it. FILL-12-22."""
    from PIL import Image
    Image.MAX_IMAGE_PIXELS = 40_000_000
    try:
        with Image.open(src) as im:
            im.seek(0)
            bg = Image.new("RGB", im.size, "white")
            rgba = im.convert("RGBA")
            bg.paste(rgba, mask=rgba.split()[3])
            bg.save(out, "JPEG", quality=92)
    except Exception:
        raise Refused(415, "That picture can't be read.")
    return Path(out)


def order(who, src, name, rng="", per_page=None, copies=1, confirm="", ref="", fill=False):''')
t = sub(t, '''    if head.startswith(b"\\xff\\xd8\\xff"):
        src = photo_pdf(src, work / f"photo-{sha[:16]}.pdf")''',
'''    mode = "fill" if fill else "fit"
    if head.startswith((b"\\x89PNG", b"GIF8")) or (head[:4] == b"RIFF" and src.read_bytes()[8:12] == b"WEBP"):
        src = as_jpeg(src, work / f"pic-{sha[:16]}.jpg")
        head = b"\\xff\\xd8\\xff"
    if head.startswith(b"\\xff\\xd8\\xff"):
        src = photo_pdf(src, work / f"photo-{sha[:16]}-{mode}.pdf", fill=bool(fill))''')
g.write_text(t, encoding="utf-8")

# --- app.py
a = PD / "app.py"
shutil.copy2(a, BK / "app.py.before-photo")
t = a.read_text(encoding="utf-8")
t = sub(t, '''                                        confirm=str(req.get("confirm") or ""), ref=it["id"])''',
'''                                        confirm=str(req.get("confirm") or ""), ref=it["id"], fill=bool(req.get("fill")))''')
a.write_text(t, encoding="utf-8")

# --- index.html
ix = PD / "static/index.html"
shutil.copy2(ix, BK / "index.html.before-photo")
t = ix.read_text(encoding="utf-8")
t = sub(t, '''      <div class="two"><a class="go look" href="/api/file/${it.id}" target="_blank" rel="noopener">&#128064; Look at it</a>''',
'''      ${/^image\\//.test(it.mime || '') ? `<div class="two fitfill" role="group" aria-label="How the picture fills the page">
        <button class="chip fit${FILL[it.id] ? '' : ' on'}" aria-pressed="${!FILL[it.id]}">&#128444;&#65039; Whole picture</button>
        <button class="chip fill${FILL[it.id] ? ' on' : ''}" aria-pressed="${!!FILL[it.id]}">&#11035; Fill the page</button></div>
        <button class="go copypic" style="width:100%;margin-top:8px">&#128203; Copy picture</button>` : ''}
      <div class="two"><a class="go look" href="/api/file/${it.id}" target="_blank" rel="noopener">&#128064; Look at it</a>''')
t = sub(t, '''const PICS = {}, SKIP = {}, SAVER = {}, CNT = {};''', '''const PICS = {}, SKIP = {}, SAVER = {}, CNT = {}, FILL = {};   // FILL-12-22: photo fills the page''')
t = sub(t, '''    const {ok, j} = await window.pdPrint('/api/print', {id, ...plan(card).body, copies: card.querySelector('.copies').value});''',
'''    const {ok, j} = await window.pdPrint('/api/print', {id, ...plan(card).body, copies: card.querySelector('.copies').value, fill: !!FILL[id]});''')
t = sub(t, '''// COPIES-12-22:''', '''// FILL-12-22: Whole picture / Fill the page, and Copy picture (as PNG; Chrome's clipboard takes PNG only).
$('#queue').addEventListener('click', async e => {
  const card = e.target.closest('.item'); if (!card) return;
  const id = card.dataset.id, ff = e.target.closest('.fitfill .chip');
  if (ff) {
    FILL[id] = ff.classList.contains('fill');
    card.querySelectorAll('.fitfill .chip').forEach(b => { const on = b.classList.contains('fill') === FILL[id]; b.classList.toggle('on', on); b.setAttribute('aria-pressed', String(on)); });
    return;
  }
  if (!e.target.closest('.copypic')) return;
  if (!window.ClipboardItem || !navigator.clipboard?.write) return toast('This phone can\\'t copy pictures. Tap Share instead.');
  try {
    const png = (async () => {
      const bmp = await createImageBitmap(await fetch('/api/file/' + id, {headers: H}).then(r => r.blob()));
      const c = document.createElement('canvas'); c.width = bmp.width; c.height = bmp.height;
      c.getContext('2d').drawImage(bmp, 0, 0);
      return new Promise(r => c.toBlob(r, 'image/png'));
    })();
    await navigator.clipboard.write([new ClipboardItem({'image/png': png})]);
    toast('Copied. Paste it in a text or an email.');
  } catch (err) { toast('Could not copy it. Tap Share instead.'); }
});
// COPIES-12-22:''')
ix.write_text(t, encoding="utf-8")
print("patched print_guard.py, app.py, index.html")
