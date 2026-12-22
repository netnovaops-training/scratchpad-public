"""12-21 AFK: shares.py (send between Mom and Jason, one copy), upload de-dupe (same file = one copy), screenshot fixes
(search + ask full width, printer card only when something is wrong, setup steps remembered, icon cache, double-share
guard), "Sent to you" at the top. Run on msdee in ~/print-dammit; idempotent."""
from pathlib import Path
import re
V = "v=1221c"
app = Path("app.py"); s = app.read_text()
def rep(a, b, t=None):
    global s
    if b in s: return
    assert a in s, a[:70]; s = s.replace(a, b, 1)
rep("import mailq   # noqa: E402", "import shares   # noqa: E402  send between Mom and Jason, one copy (12-21)\nimport mailq   # noqa: E402")
rep('''        if path == "/api/mailq" and mailq.get(''', '''        if path == "/api/share/inbox" and shares.get(self, path, self.who(), sys.modules[__name__]):   # 12-21
            return
        if path == "/api/mailq" and mailq.get(''')
rep('''        if path == "/api/mailq/done":''', '''        if path in ("/api/share/send", "/api/share/seen"):   # send to Mom/Jason (12-21): CSRF first
            if not self.writable():
                return self.send(403, {"error": "blocked"})
            try:
                body = json.loads(self.rfile.read(max(0, min(int(self.headers.get("Content-Length") or 0), 2000))) or b"{}")
            except ValueError:
                return self.send(400, {"error": "bad json"})
            shares.post(self, path, body if isinstance(body, dict) else {}, email, sys.modules[__name__])
            return
        if path == "/api/mailq/done":''')
# de-dupe: same bytes already in the list = keep one copy (Jason 12-21)
rep('''        FILES.mkdir(parents=True, exist_ok=True)
        kind = next(''', '''        FILES.mkdir(parents=True, exist_ok=True)
        sha = hashlib.sha256(body).hexdigest()
        same = next((i for i in load() if i.get("sha") == sha), None)
        if same:   # 12-21: the same file again (or shared back) = keep the one copy, say so
            return self.send(200, {**same, "dup": True})
        kind = next(''')
rep('''def new_item(email, name, ext, mime, size, status="queued", pages=None):''', '''def file_sha(it):
    """sha256 of an item's stored original (12-21 de-dupe); "" if the file is gone."""
    f = FILES / (it.get("orig") or f"{it['id']}.{it['ext']}")
    try:
        return hashlib.sha256(f.read_bytes()).hexdigest()
    except OSError:
        return ""


def new_item(email, name, ext, mime, size, status="queued", pages=None):''')
rep('''    with LOCK:
        q = load()
        q.insert(0, it)
        save(q)''', '''    it.setdefault("sha", file_sha(it))
    with LOCK:
        q = load()
        for old in q:   # 12-21: older items get their fingerprint once, so de-dupe covers them too
            if "sha" not in old:
                old["sha"] = file_sha(old)
        q.insert(0, it)
        save(q)''')
if "\nimport hashlib" not in s:
    s = s.replace("\nimport json", "\nimport hashlib\nimport json", 1)
app.write_text(s)
d = Path("Dockerfile"); t = d.read_text()
if "shares.py" not in t:
    t = t.replace("mailq.py /app/", "mailq.py shares.py /app/"); assert "shares.py" in t; d.write_text(t)

# ---- page ----
h = Path("static/index.html"); s = h.read_text()
rep('<link rel="stylesheet" href="/find.css">', f'<link rel="stylesheet" href="/find.css?{V}">')
s = re.sub(r'<link rel="stylesheet" href="/find\.css\?v=[\w]+">', f'<link rel="stylesheet" href="/find.css?{V}">', s)
s = re.sub(r'<script src="/find\.js(\?v=\w+)?"></script>', f'<script src="/find.js?{V}"></script>', s)
rep('<section id="setupcheck"', '''<section id="inbox" aria-label="Sent to you" hidden><h2>&#128236; Sent to you</h2><div id="inboxlist"></div></section>
<section id="setupcheck"''')
rep('<section id="printer" class="banner"><strong>Checking the printer…</strong></section>',
    '<section id="printer" class="banner" hidden><strong>Checking the printer…</strong></section>')
# printer card: only when something needs her (ready = hidden; toner still shows in the alert when low)
rep("  b.className = 'banner' + (p.ok ? '' : ' bad');", "  b.className = 'banner' + (p.ok ? '' : ' bad'); b.hidden = p.ok;   // 12-21 Jason: show it only when something is wrong")
rep('''<button class="go" id="scanmail">''', '''<button class="go sendto" id="scansend">&#128156; Send to <span class="othername">Jason</span></button><button class="go" id="scanmail">''')
# setup: remember "installed"; come back only when the browser says it can be installed again
rep("const standalone = matchMedia('(display-mode: standalone)').matches || navigator.standalone;",
    "const standalone = matchMedia('(display-mode: standalone)').matches || navigator.standalone;\n"
    "if (standalone) localStorage.pdInstalled = '1';   // 12-21: once installed, don't nag in the browser tab either")
rep("  e.preventDefault(); deferred = e;", "  e.preventDefault(); deferred = e; localStorage.removeItem('pdInstalled');   // browser says: not installed")
rep("addEventListener('appinstalled', () => { $('#install').hidden = true; });",
    "addEventListener('appinstalled', () => { $('#install').hidden = true; localStorage.pdInstalled = '1'; });")
rep("if (!standalone) setTimeout(() => { if (!deferred) {", "if (!standalone) setTimeout(async () => {\n"
    "  if (!deferred && navigator.getInstalledRelatedApps && (await navigator.getInstalledRelatedApps().catch(() => [])).length) localStorage.pdInstalled = '1';\n"
    "  if (!deferred && !localStorage.pdInstalled) {")
# double-share guard (Jason: share sheet re-opens and shares again)
rep("$('#scanshare').onclick = async () => {\n", "$('#scanshare').onclick = async () => {\n  if (window.pdSharing) return; window.pdSharing = true; setTimeout(() => window.pdSharing = false, 3000);   // 12-21: one sheet per tap\n")
JS = r'''
// ---- 12-21: send to Mom/Jason (one copy) + "Sent to you" at the top -------------------------------------------
let OTHER = 'Jason';
async function inbox(){
  const r = await fetch('/api/share/inbox', {headers:H}).then(r => r.ok ? r.json() : null).catch(() => null);
  if (!r) return;
  OTHER = r.other; document.querySelectorAll('.othername').forEach(x => x.textContent = OTHER);
  $('#inbox').hidden = !r.items.length;
  $('#inboxlist').innerHTML = r.items.map(x => `<div class="banner sent" data-sid="${x.id}">
    <strong>&#128156; ${esc(x.from)} sent you: ${esc(x.title)}</strong><div class="meta">${when(x.at)}</div>
    <div class="row"><a class="go" href="${x.kind === 'paper' ? '/api/paper/' + encodeURIComponent(x.ref) + '.pdf' : '/api/file/' + encodeURIComponent(x.ref)}" target="_blank" rel="noopener">&#128196; Open it</a>
    <button class="go seen">&#10003; Done</button></div></div>`).join('');
}
$('#inbox').addEventListener('click', async e => {
  const b = e.target.closest('.seen'); if (!b) return;
  const c = b.closest('[data-sid]');
  await fetch('/api/share/seen', {method:'POST', headers:{...H,'Content-Type':'application/json'}, body: JSON.stringify({id: +c.dataset.sid})});
  inbox();
});
async function sendTo(kind, ref, page, btn){
  btn.disabled = true;
  const r = await fetch('/api/share/send', {method:'POST', headers:{...H,'Content-Type':'application/json'}, body: JSON.stringify({kind, ref, page})}).catch(() => null);
  const j = r ? await r.json().catch(() => ({})) : {};
  btn.textContent = r && r.ok ? '✓ Sent to ' + j.to : 'Did not send. Tap to try again.'; btn.disabled = !!(r && r.ok);
}
window.pdSendTo = sendTo;
$('#scansend').onclick = e => sendTo('item', SC.id, 1, e.currentTarget);
$('#queue').addEventListener('click', e => {
  const b = e.target.closest('.sendto'); if (!b) return;
  e.stopPropagation(); sendTo('item', b.closest('.item').dataset.id, 1, b);
}, true);
inbox(); setInterval(inbox, 60000);
'''
if "async function inbox()" not in s:
    i = s.rindex("</script>", 0, s.index(f'<script src="/find.js?{V}">'))
    s = s[:i] + JS + s[i:]
# a Send button on every print-list item
rep('''        · <a href="/api/file/${it.id}" target="_blank">look at it</a></div>''',
    '''        · <a href="/api/file/${it.id}" target="_blank">look at it</a>
        · <button class="link sendto">&#128156; Send to <span class="othername">${esc(OTHER)}</span></button></div>''')
# upload says "already there" instead of adding a copy
rep("  toast(r.ok ? 'Added ' + name : (j.error || 'That one did not upload'));",
    "  toast(r.ok ? (j.dup ? 'You already have “' + (j.name || name) + '”. Kept one copy.' : 'Added ' + name) : (j.error || 'That one did not upload'));")
h.write_text(s)
print("patched")
