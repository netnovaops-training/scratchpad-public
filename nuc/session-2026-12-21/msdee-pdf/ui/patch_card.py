"""patch_card.py (2026-12-21, Part 1/6 "print easier"): the print card.
- BUG FIX: "Make it" had class "go", and the click handler treats any .go as Print -> pressing Make it PRINTED the
  paper. Print now listens only to .printbtn.
- Layout (better-layout): info line; "Look at it" + "Share" as two equal buttons (Share no longer wraps alone);
  Pages · Copies − n + · one big Print; extras in a closed <details> "More: summary, make it nicer" with Summary
  first; Remove last. Open extras stay open across the 30 s refresh."""
import pathlib
p = pathlib.Path("static/index.html")
s = p.read_text()

def rep(a, b):
    global s
    assert s.count(a) == 1, a[:70]
    s = s.replace(a, b)

rep('''      <div class="meta">${it.pages ? it.pages + ' page' + (it.pages > 1 ? 's' : '') + ' · ' : ''}added by ${esc(it.by)} ${when(it.added)}
        · <a href="/api/file/${it.id}" target="_blank">look at it</a>
        · <button class="link sharepg">&#128228; Share</button></div>
      <div class="row">
        <label>Pages <input class="range" placeholder="all" value="${esc(it.range || '')}" inputmode="numeric"></label>
        <label>Copies <input class="copies" type="number" min="1" max="20" value="${it.copies || 1}"></label>
        <button class="go">${it.status === 'queued' ? 'Print' : 'Print again'}</button>
        <button class="link del">Remove</button>
      </div>
      <div class="row">''',
'''      <div class="meta">${it.pages ? it.pages + ' page' + (it.pages > 1 ? 's' : '') + ' · ' : ''}added by ${esc(it.by)} ${when(it.added)}</div>
      <div class="two"><a class="go look" href="/api/file/${it.id}" target="_blank" rel="noopener">&#128064; Look at it</a>
        <button class="go sharepg">&#128228; Share</button></div>
      <div class="printrow">
        <label class="pg">Pages <input class="range" placeholder="all" value="${esc(it.range || '')}" inputmode="numeric"></label>
        <div class="cnt" role="group" aria-label="Copies"><span>Copies</span>
          <button class="go less" aria-label="One less copy">&minus;</button>
          <input class="copies" type="number" min="1" max="20" value="${it.copies || 1}" aria-label="How many copies">
          <button class="go more" aria-label="One more copy">+</button></div>
        <button class="go printbtn">&#128424; ${it.status === 'queued' ? 'Print' : 'Print again'}</button>
      </div>
      <details class="extras"${OPEN.has(it.id) ? ' open' : ''}><summary>&#10024; More: summary, make it nicer&hellip;</summary>
      <button class="go nicer summary">&#128221; Summary: just what I need</button>
      <div class="row">''')
rep('''        <button class="go nicer">&#10024; Make it</button>
      </div>
    </div>`).join('')''',
'''        <button class="go nicer">&#10024; Make it</button>
      </div></details>
      <button class="link del">Remove</button>
    </div>`).join('')''')
rep('''  if (e.target.classList.contains('go')) {
    const body''', '''  const t = e.target.closest('button') || e.target;
  if (t.classList.contains('less') || t.classList.contains('more')) {   // CARD-12-21: copies − / +
    const c = card.querySelector('.copies'); c.value = Math.max(1, Math.min(20, (+c.value || 1) + (t.classList.contains('more') ? 1 : -1)));
    return;
  }
  if (t.classList.contains('printbtn')) {   // CARD-12-21: was ".go", which also matched "Make it" (printed by mistake)
    const body''')
rep('''  } else if (e.target.classList.contains('nicer')) {
    const action = card.querySelector('.action').value''',
'''  } else if (t.classList.contains('nicer')) {
    const action = t.classList.contains('summary') ? 'short' : card.querySelector('.action').value''')
rep('''$('#queue').onclick = async e => {''', '''const OPEN = new Set();   // CARD-12-21: cards whose "More" is open stay open across the 30 s refresh
$('#queue').addEventListener('toggle', e => { const c = e.target.closest('.item');
  if (c && e.target.classList.contains('extras')) e.target.open ? OPEN.add(c.dataset.id) : OPEN.delete(c.dataset.id); }, true);
$('#queue').onclick = async e => {''')
s = s[::-1].replace('''</style>'''[::-1], ('''/* CARD-12-21 (better-layout): 8px inside a group, 16px between groups; no fixed heights */
.item .two{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:8px;margin-block:12px 16px}
.item .two>.go{min-height:48px;display:flex;align-items:center;justify-content:center;gap:6px;text-decoration:none;font-size:17px;padding:8px}
.item .printrow{display:flex;flex-wrap:wrap;gap:12px;align-items:flex-end}
.item .printrow .pg input{width:96px}
.item .cnt{display:grid;grid-template-columns:auto auto auto;column-gap:6px;row-gap:4px;align-items:center;font-size:14px;color:var(--soft)}
.item .cnt span{grid-column:1/-1}
.item .cnt button{min-width:48px;min-height:48px;font-size:22px;padding:0}
.item .cnt input{width:64px;text-align:center;min-height:48px}
.item .printbtn{flex:1 1 150px;min-height:56px;font-size:20px;font-weight:700}
.item .extras{margin-top:16px;background:var(--lilac);border-radius:var(--r-field,12px);padding:4px 12px}
.item .extras[open]{padding-bottom:12px}
.item .extras summary{cursor:pointer;min-height:48px;display:flex;align-items:center;font-weight:700;color:var(--bolt)}
.item .extras .summary{width:100%;min-height:52px;margin-block:4px 12px;font-size:17px}
.item .extras .row{display:flex;flex-wrap:wrap;gap:8px}
.item .extras select{max-width:100%}
.item>.del{margin-top:12px}
</style>''')[::-1], 1)[::-1]
p.write_text(s)
print("ok")

# (after first look) "Look at it" is a link: give it the button shape
