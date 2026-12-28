"""12-21 AFK: Devices card (Jason only) in Printer settings: list device links, switch one off, make a new one
(the link is shown once on Jason's own screen, with Copy). Run on msdee; idempotent."""
from pathlib import Path
h = Path("static/index.html"); s = h.read_text()
CARD = '''<div id="devcard" class="banner" hidden>
  <strong>&#128241; Devices that can open Print Dammit</strong>
  <div class="meta">Each phone or computer has its own private link. Switch one off if a phone is lost.</div>
  <ul id="devlist" style="padding-left:18px"></ul>
  <div class="row"><input id="devname" placeholder="Name, e.g. Mom's tablet" style="flex:1;width:auto" aria-label="Device name">
    <select id="devwho" aria-label="Whose device"><option value="mom">Mom</option><option value="jason">Jason</option><option value="z">Zanetta</option></select>
    <button class="go" id="devnew">Make a link</button></div>
  <div class="row" id="devout" hidden><input id="devlink" readonly style="flex:1;width:auto" aria-label="New link"><button class="go" id="devcopy">Copy</button></div>
  <div class="meta" id="devmsg" role="status"></div>
</div>
'''
if 'id="devcard"' not in s:
    s = s.replace('<div id="fwcard" class="banner" hidden>', CARD + '<div id="fwcard" class="banner" hidden>', 1)
JS = r'''
// ---- 12-21: Devices card (Jason only; Mom/Zanetta get 403 and never see it) ----
async function devices(){
  const r = await fetch('/api/devices', {headers:H}); if (!r.ok) return;
  const list = await r.json(); $('#devcard').hidden = false;
  const ago = t => t ? when(t) : 'not opened yet';
  $('#devlist').innerHTML = list.filter(d => !d.off).map(d => `<li>${esc(d.name)} · ${esc({'user5@example.com':'Mom','zanetta@msdee.local':'Zanetta'}[d.who] || 'Jason')} · last used ${ago(d.seen)}
    <button class="link" data-off="${esc(d.id)}">Switch off</button></li>`).join('') || '<li>None yet</li>';
}
$('#devlist').onclick = async e => {
  const b = e.target.closest('[data-off]'); if (!b) return;
  if (!confirm('Switch this link off? That device will need a new link.')) return;
  await fetch('/api/devices', {method:'POST', headers:{...H,'Content-Type':'application/json'}, body: JSON.stringify({action:'off', id:b.dataset.off})});
  devices();
};
$('#devnew').onclick = async () => {
  const name = $('#devname').value.trim(); if (!name) { $('#devmsg').textContent = 'Give it a name first.'; return; }
  const r = await fetch('/api/devices', {method:'POST', headers:{...H,'Content-Type':'application/json'}, body: JSON.stringify({action:'new', name, who: $('#devwho').value})});
  const j = await r.json().catch(() => ({}));
  if (!r.ok) { $('#devmsg').textContent = j.error || 'Did not work.'; return; }
  $('#devlink').value = j.link; $('#devout').hidden = false; $('#devname').value = '';
  $('#devmsg').textContent = 'Send this link to that device only. It is shown once.'; devices();
};
$('#devcopy').onclick = async () => { await navigator.clipboard.writeText($('#devlink').value).catch(() => {}); $('#devmsg').textContent = 'Copied.'; };
devices();
'''
if "async function devices()" not in s:
    i = s.index("async function inbox(){")
    s = s[:i] + JS + "\n" + s[i:]
h.write_text(s); print("ok")
