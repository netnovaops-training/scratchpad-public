"""Wire scan.py into Print Dammit on msdee (12-21, ticket 1413 Part 6b). Run in ~/print-dammit. Idempotent.

app.py: import scan; POST /api/scan* (CSRF first) -> scan.post; to_outbox also drops PDFs into Mom's own Paperless
consume folder (/consume, mounted read-write) so everything she sends or scans lands in her Paperless -> Find.
Dockerfile: COPY scan.py. compose.yml: /consume + /papers already mounted; adds the consume mount.
static/index.html: 📠 Scan a paper button + scan panel (glass / feeder, add page, done, share, download, print).
"""
from pathlib import Path

app = Path("app.py")
s = app.read_text()
if "import scan" not in s:
    s = s.replace("import find   # noqa: E402", "import scan   # noqa: E402  Scan a paper over eSCL (12-21, ticket 1413)\nimport find   # noqa: E402", 1)
    old = '        if path.startswith(("/api/find/", "/api/paper/")):'
    new = '''        if path.startswith("/api/scan"):   # Scan a paper (12-21): CSRF checked first
            if not self.writable():
                return self.send(403, {"error": "blocked"})
            try:
                body = json.loads(self.rfile.read(max(0, min(int(self.headers.get("Content-Length") or 0), 2000))) or b"{}")
            except ValueError:
                return self.send(400, {"error": "bad json"})
            if scan.post(self, path, body if isinstance(body, dict) else {}, email, sys.modules[__name__]):
                return
            return self.send(404, {"error": "not found"})
'''
    assert old in s
    s = s.replace(old, new + old, 1)
    old = "    j = OUTBOX / f\"{it['id']}.json\"\n"
    new = '''    consume = Path("/consume")   # Mom's own Paperless (12-21): PDFs only; it OCRs, then Find indexes them
    if it["ext"] == "pdf" and consume.is_dir():
        safe = re.sub(r"[^\\w .()-]", "", it["name"])[:80] or it["id"]
        (consume / f"{safe.removesuffix('.pdf')}-{it['id'][:6]}.pdf").write_bytes(f.read_bytes())
'''
    assert old in s
    s = s.replace(old, new + old, 1)
    if "\nimport sys" not in s:
        s = s.replace("import threading\n", "import sys\nimport threading\n", 1)
    app.write_text(s)

d = Path("Dockerfile")
t = d.read_text()
if "scan.py" not in t:
    d.write_text(t.replace("find.py /app/", "find.py scan.py /app/"))

c = Path("compose.yml")
t = c.read_text()
if ":/consume" not in t:
    old = "      - /mnt/pat-usb/papers:/papers   # Find my papers"
    assert old in t
    t = t.replace(old, "      - /mnt/pat-usb/paperless/consume:/consume   # her own Paperless picks up what she sends/scans (12-21)\n" + old, 1)
    c.write_text(t)

h = Path("static/index.html")
t = h.read_text()
if 'id="scanbtn"' not in t:
    old = '<input type="file" id="file" multiple hidden>\n</section>'
    assert old in t
    t = t.replace(old, '''<input type="file" id="file" multiple hidden>
<button class="add" id="scanbtn" style="margin-top:10px">&#128224; Scan a paper</button>
<div id="scanbox" class="banner" hidden>
  <strong id="scantitle">Scan a paper</strong>
  <div class="meta" id="scanhow">Paper on the glass face down, or papers in the feeder on top face up.</div>
  <div class="row" id="scanpick"><button class="go" data-src="glass">From the glass</button><button class="go" data-src="feeder">From the feeder</button><button class="link" id="scanclose">Close</button></div>
  <div class="row" id="scanmore" hidden><button class="go" data-src="glass">+ Add a page</button><button class="go" id="scandone">Done</button></div>
  <div class="row" id="scanout" hidden><button class="go" id="scanshare">&#128228; Share</button><a class="go" id="scandl" download>&#11015; Download</a><button class="go" id="scanprint">&#128424; Print a copy</button><button class="link" id="scanclose2">Close</button></div>
</div>
</section>''', 1)
    js = '''
// Scan a paper (12-21, ticket 1413): the Pi asks the Brother over the home network; the PDF lands in the list below.
const SC = {id: null};
function scanReset(){ SC.id = null; $('#scantitle').textContent = 'Scan a paper'; $('#scanpick').hidden = false; $('#scanmore').hidden = true; $('#scanout').hidden = true; }
$('#scanbtn').onclick = () => { scanReset(); $('#scanbox').hidden = false; };
$('#scanclose').onclick = $('#scanclose2').onclick = () => { $('#scanbox').hidden = true; scanReset(); };
$('#scanbox').addEventListener('click', async e => {
  const b = e.target.closest('button[data-src]'); if (!b) return;
  $('#scanbox').querySelectorAll('button').forEach(x => x.disabled = true);
  $('#scantitle').textContent = 'Scanning… (about 20 seconds a page)';
  const r = await fetch('/api/scan', {method:'POST', headers:{...H,'Content-Type':'application/json'},
    body: JSON.stringify({source: b.dataset.src, add_to: SC.id || undefined})});
  const j = await r.json().catch(() => ({}));
  $('#scanbox').querySelectorAll('button').forEach(x => x.disabled = false);
  if (!r.ok) { $('#scantitle').textContent = j.error || 'That scan did not work. Try again.'; return; }
  SC.id = j.id; $('#scantitle').textContent = 'Got it: ' + j.pages + ' page' + (j.pages > 1 ? 's' : '') + '. Another page?';
  $('#scanpick').hidden = true; $('#scanmore').hidden = false; state();
});
$('#scandone').onclick = async () => {
  const r = await fetch('/api/scan/done', {method:'POST', headers:{...H,'Content-Type':'application/json'}, body: JSON.stringify({id: SC.id})});
  if (!r.ok) { toast('That scan is gone. Start a new one.'); return scanReset(); }
  $('#scantitle').textContent = 'Saved. It is in your papers now.';
  $('#scanmore').hidden = true; $('#scanout').hidden = false; $('#scandl').href = '/api/file/' + SC.id; $('#scandl').download = 'Scan ' + new Date().toLocaleDateString() + '.pdf';
  if (!/Android|iPhone|iPad/i.test(navigator.userAgent)) $('#scandl').click();   // on a PC: download at once
};
$('#scanshare').onclick = async () => {
  const blob = await (await fetch('/api/file/' + SC.id, {headers:H})).blob();
  const file = new File([blob], $('#scandl').download || 'Scan.pdf', {type:'application/pdf'});
  if (navigator.canShare && navigator.canShare({files:[file]})) { try { await navigator.share({files:[file], title:'Scan'}); } catch (_) {} }
  else $('#scandl').click();
};
$('#scanprint').onclick = () => { const it = document.querySelector('.item[data-id="' + SC.id + '"] .go'); if (it) it.click(); else toast('Find it in the list below and tap Print.'); };
'''
    old = "$('#camchip').onclick = () => $('#cam').click();"
    assert old in t
    t = t.replace(old, old + js, 1)
    h.write_text(t)
print("patched")
