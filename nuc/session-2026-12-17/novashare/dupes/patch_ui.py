"""Phone side of the duplicate check + the Share-with-someone offer + help files (12-17). Run in ~/nuc-homelab/intake."""
import pathlib
p = pathlib.Path("atomic_ui.py"); s = p.read_text()
JS_DUPES = r"""
// DUPLICATE CHECK BEFORE UPLOAD (12-17, P2-API-novashare-skip-duplicates-before-upload-quick; server side dupes.py).
// The same numbers the server keeps: sampleFp = sha256(size + '|' + data), data = the whole file up to 3 MiB, else
// 1 MiB at the start, the middle ((size - 1 MiB) / 2, rounded down) and the end. Files up to 64 MiB also send their
// full sha256: a full match is EXACT and skipped; a bigger file only sample-matches (LIKELY), so the person is asked
// (default Skip after 10 s; Jason 12-17). No answer from the server = upload as before: this never blocks a share.
const SMP = 1 << 20, SMALL = 64 << 20;
const hex = b => Array.from(new Uint8Array(b), x => x.toString(16).padStart(2, '0')).join('');
async function sampleFp(blob) {
  const size = blob.size, mid = Math.floor((size - SMP) / 2);
  const parts = size <= 3 * SMP ? [blob] : [blob.slice(0, SMP), blob.slice(mid, mid + SMP), blob.slice(size - SMP)];
  const body = await new Blob([new TextEncoder().encode(size + '|'), ...parts]).arrayBuffer();
  return hex(await crypto.subtle.digest('SHA-256', body));
}
function askSkip(f, a) {
  const box = $('dupask');
  if (!box) return Promise.resolve(true);
  return new Promise(done => {
    let left = 10, t = 0;
    const text = () => { $('dupq').textContent = 'Looks like ' + f.name + ' is already there' +
      (a.name ? ' (saved ' + a.when + ' as ' + a.name + ')' : '') + '. Skipping in ' + left + ' s.'; };
    const end = v => { clearInterval(t); box.hidden = true; done(v); };
    box.hidden = false; text(); $('dupskip').focus();
    t = setInterval(() => { if (--left <= 0) end(true); else text(); }, 1000);
    $('dupskip').onclick = () => end(true); $('dupsend').onclick = () => end(false);
  });
}
async function dupeCheck(recs) {
  const todo = [];
  for (const rec of recs) for (const f of rec.files) if (!f.results && f.blob && f.blob.size > 0) todo.push({rec, f});
  if (!todo.length || !(globalThis.crypto && crypto.subtle)) return;
  say('Checking what is already there…');
  let n = 0, bytes = 0;
  for (let i = 0; i < todo.length; i += 50) {
    const part = todo.slice(i, i + 50);
    let ans = null;
    try {
      const q = [];
      for (const {f} of part) {
        const size = f.blob.size, x = {size, fp: await sampleFp(f.blob)};
        if (size <= SMALL) x.full = hex(await crypto.subtle.digest('SHA-256', await f.blob.arrayBuffer()));
        q.push(x);
      }
      const res = await fetch('dupe/check', {method: 'POST', body: JSON.stringify({files: q}),
        headers: {'Content-Type': 'application/json', 'Accept': 'application/json'}});
      if (res.ok) ans = (await res.json()).files;
    } catch { ans = null; }            // no answer: these files upload as before
    if (!Array.isArray(ans)) continue;
    for (let j = 0; j < part.length; j++) {
      const a = ans[j] || {}, {rec, f} = part[j];
      if (a.match === 'exact' || (a.match === 'likely' && await askSkip(f, a))) {
        f.results = [{name: f.name, status: 'duplicate', path: a.name || ''}]; await put(rec); n++; bytes += f.blob.size;
      }
    }
  }
  if (n) fetch('dupe/skipped', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({n, bytes})}).catch(() => {});
}
// SHARE WITH SOMEONE? (12-17, Jason: after uploading, ask). Only where the relay exists (Novashare theme): the sent
// shares are copied into the picker's own store and /relay/share opens with them, exactly like a fresh share.
const done_recs = [];
async function offerShare() {
  const box = $('offer');
  if (!box || !done_recs.length) return;
  box.hidden = false;
  $('offeryes').onclick = async () => {
    const rec = done_recs[done_recs.length - 1], key = Date.now() + '-' + Math.random().toString(36).slice(2, 8);
    const copy = {key, created: Date.now(), title: rec.title, text: rec.text, url: rec.url,
                  files: rec.files.map(f => ({name: f.name, type: f.type, size: f.size, blob: f.blob}))};
    try {
      const d = await new Promise((ok, no) => { const r = indexedDB.open('novashare-pick', 1);
        r.onupgradeneeded = () => r.result.createObjectStore('pending', {keyPath: 'key'}); r.onsuccess = () => ok(r.result); r.onerror = () => no(r.error); });
      await new Promise((ok, no) => { const t = d.transaction('pending', 'readwrite'); t.objectStore('pending').put(copy); t.oncomplete = ok; t.onerror = () => no(t.error); });
      location.assign('relay/share?k=' + encodeURIComponent(key));
    } catch { say('This phone could not keep a copy to share. Share it again and pick a person.'); }
  };
}
"""
R = [
 ("async function main() {\n", JS_DUPES + "async function main() {\n"),
 ("  if (recs.some(r => r.files.some(f => isVid(f) && !f.results))) shelf = await askLibrary();",
  "  await dupeCheck(recs);   // 12-17: skip what is already there before anything is sent\n"
  "  if (recs.some(r => r.files.some(f => isVid(f) && !f.results))) shelf = await askLibrary();"),
 ("    await del(rec.key); cur = null; if (stop) stop.hidden = true;\n",
  "    await del(rec.key); cur = null; if (stop) stop.hidden = true; done_recs.push(rec);\n"),
 ("  showAbyss();\n", "  showAbyss(); if (!anyBad) offerShare();\n"),
 ("<ul id=list></ul><!--LIB-PICK-->",
  "<ul id=list></ul><!--LIB-PICK-->"
  "<div id=dupask class=ask hidden role=alertdialog aria-labelledby=dupq><p id=dupq></p>"
  "<button id=dupskip type=button>Skip</button> <button id=dupsend type=button>Send anyway</button></div>"
  "<!--SHARE-OFFER-->"),
 ("a.done{display:flex;",
  ".ask,.offer{margin:12px 0;padding:12px;border-radius:10px;background:rgba(255,255,255,.06)}.ask p,.offer p{margin:0 0 8px}"
  ".offer a{margin-right:12px}   /* 12-17 duplicate question + share offer */\na.done{display:flex;"),
]
for a, b in R:
    assert s.count(a) == 1, ("not unique", a[:60], s.count(a))
    s = s.replace(a, b)
# the offer box only where the relay exists (PICKER = Novashare theme); same placeholder pattern as <!--LIB-PICK-->
a = 'page = PAGE.replace("<!--ABYSS-BUTTON-->", btn).replace("<!--LIB-PICK-->", lib)'
assert s.count(a) == 1
s = s.replace(a, a + '.replace("<!--SHARE-OFFER-->", OFFER if PICKER else "")')
s += r'''

import pathlib  # noqa: E402
# --- 12-17: Share-with-someone offer + Jason's help files (guide PDF + 1-minute demo), served behind the same sign-in
OFFER = ('<div id=offer class=offer hidden><p>Share it with someone too? It goes locked to the person you pick.</p>'
         '<button id=offeryes type=button>Pick a person</button> '
         '<a href="help/Novashare-and-Abyss-guide.pdf" target=_blank rel=noopener>How it works (PDF)</a>'
         '<a href="help/Novashare-demo.mp4" target=_blank rel=noopener>1-minute demo</a></div>')
_HELP = {"Novashare-and-Abyss-guide.pdf": "application/pdf", "Novashare-demo.mp4": "video/mp4"}
_HELP_DIR = pathlib.Path(__file__).with_name("help_static")


@router.get("/help/{name}")
def help_file(name: str):
    """Only the two named files; anything else is 404 (no path from the request reaches the disk)."""
    from fastapi.responses import FileResponse, JSONResponse
    kind = _HELP.get(name)
    if not kind or not (_HELP_DIR / name).is_file():
        return JSONResponse({"error": "not found"}, status_code=404)
    return FileResponse(_HELP_DIR / name, media_type=kind, headers={"Cache-Control": "private, max-age=86400"})
'''
p.write_text(s); print("ui patched")
