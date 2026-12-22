"""12-21 AFK (Zanetta): "Ask for a scan". A small box under Scan a paper: what to scan + tick who; the ask shows at the
top of their page under "Sent to you" with "Scan it now" (opens the scanner; the share page then has the asker
ticked) and "Done". Run on msdee in ~/print-dammit; idempotent."""
from pathlib import Path
import re
V = "v=1221m"
app = Path("app.py"); s = app.read_text()
def rep(a, b):
    global s
    if b in s: return
    assert a in s, a[:70]; s = s.replace(a, b, 1)
rep('if path in ("/api/share/send", "/api/share/seen"):', 'if path in ("/api/share/send", "/api/share/seen", "/api/share/ask", "/api/share/askdone"):')
app.write_text(s)

h = Path("static/index.html"); s = h.read_text()
s = re.sub(r'/find\.(css|js)\?v=\w+', lambda m: f'/find.{m.group(1)}?{V}', s)
rep('''  <div class="row" id="scanout" hidden>''', '''  <div class="row" id="scanout" hidden>''')
rep('''</div>
</section>
<section class="group" id="g-make">''', '''</div>
<details id="askscan" class="banner"><summary>&#128587; Ask someone to scan something</summary>
  <label for="askwhat">What should they scan?</label>
  <input id="askwhat" maxlength="300" placeholder="Example: my birth certificate, the blue folder in the desk">
  <div class="sto" id="askto"></div>
  <div class="row"><button class="go" id="askgo">&#128228; Send my ask</button></div>
  <div class="meta" id="askmsg" role="status"></div>
</details>
</section>
<section class="group" id="g-make">''')
rep('''  $('#inbox').hidden = !r.items.length;''', '''  $('#inbox').hidden = !r.items.length && !(r.asks || []).length;
  if (!$('#askto').children.length) $('#askto').innerHTML = (r.others || []).map(n => `<label><input type="checkbox" value="${esc(n)}"> ${esc(n)}</label>`).join('');''')
rep('''    <button class="go seen">&#10003; Done</button></div></div>`).join('');''', '''    <button class="go seen">&#10003; Done</button></div></div>`).join('') + (r.asks || []).map(x => `<div class="banner sent ask" data-aid="${x.id}" data-from="${esc(x.from)}">
    <strong>&#128587; ${esc(x.from)} asks you to scan: ${esc(x.what)}</strong><div class="meta">${when(x.at)}</div>
    <div class="row"><button class="go scannow">&#128224; Scan it now</button><button class="go askdone">&#10003; Done</button></div></div>`).join('');''')
rep('''$('#inbox').addEventListener('click', async e => {
''', '''$('#inbox').addEventListener('click', async e => {
  const sn = e.target.closest('.scannow');
  if (sn) { window.pdAskFrom = [sn.closest('[data-from]').dataset.from]; $('#scanbtn').click(); $('#scanbtn').scrollIntoView({block:'start'}); return; }
  const ad = e.target.closest('.askdone');
  if (ad) { await fetch('/api/share/askdone', {method:'POST', headers:{...H,'Content-Type':'application/json'}, body: JSON.stringify({id: +ad.closest('[data-aid]').dataset.aid})}); return inbox(); }
''')
rep('''inbox(); setInterval(inbox, 60000);''', '''inbox(); setInterval(inbox, 60000);
$('#askgo').onclick = async e => {
  const b = e.currentTarget, to = [...document.querySelectorAll('#askto input:checked')].map(x => x.value);
  if (!$('#askwhat').value.trim() || !to.length) { $('#askmsg').textContent = 'Type what to scan and tick who to ask.'; return; }
  b.disabled = true;
  const r = await fetch('/api/share/ask', {method:'POST', headers:{...H,'Content-Type':'application/json'}, body: JSON.stringify({what: $('#askwhat').value, to})}).catch(() => null);
  const j = r ? await r.json().catch(() => ({})) : {};
  $('#askmsg').textContent = r && r.ok ? '✓ Asked ' + j.to + '. It shows at the top of their page.' : (j.error || 'Did not send. Tap to try again.');
  if (r && r.ok) $('#askwhat').value = '';
  b.disabled = false;
};''')
h.write_text(s)
print("patched")
