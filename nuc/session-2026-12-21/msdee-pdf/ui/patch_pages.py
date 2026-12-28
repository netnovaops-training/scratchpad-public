"""PAGES-12-21 (plan Part 2): each page picture gets − n + (0 = skip, blank pages start at 0). A line says exactly
what prints: "Page 1 ×3, page 2 ×1 → 4 sheets × 2 copies = 8 sheets"; over 20 it turns red and Print waits.
Copies (the box under the pictures) = collated copies of the whole set. Run on pat in ~/print-dammit."""
import shutil
from pathlib import Path
H = Path.home() / "print-dammit"; B = Path.home() / "archive-pd/2026-12-21"
shutil.copy2(H / "static/index.html", B / "index.html.before-pages")
def sub(t, o, n):
    assert t.count(o) == 1, (o[:70], t.count(o)); return t.replace(o, n)
p = H / "static/index.html"; s = p.read_text()
a = s.index("function drawThumbs(card) {"); b = s.index("function saverHtml(id, n) {")
s = s[:a] + r"""function counts(id) {   // PAGES-12-21: {page: copies}; blank pages start at 0
  const info = PICS[id];
  return CNT[id] || (CNT[id] = Object.fromEntries(info.pages.map(p => [p.n, p.blank ? 0 : 1])));
}
function plan(card) {   // what will print, in words, and the body for /api/print
  const id = card.dataset.id, sets = Math.max(1, +card.querySelector('.copies').value || 1);
  if (!PICS[id] || !PICS[id].pages || PICS[id].pages.length < 2) return {sets, body: {}};
  const c = counts(id), on = Object.keys(c).map(Number).filter(n => c[n] > 0).sort((a, b) => a - b);
  const pages = on.reduce((t, n) => t + c[n], 0), multi = on.some(n => c[n] > 1);
  return {sets, pages, sheets: pages * sets, on, c,
    body: multi ? {per_page: Object.fromEntries(on.map(n => [n, c[n]]))} : {range: on.length === PICS[id].pages.length ? '' : rangeOf(on)}};
}
function sumLine(card) {
  const P = plan(card), el = card.querySelector('.tnote'); if (!el || P.pages === undefined) return;
  const what = P.on.map(n => `page ${n} ×${P.c[n]}`).join(', ');
  el.innerHTML = P.pages ? `Printing: ${what} → <b>${P.pages} sheet${P.pages === 1 ? '' : 's'}</b>` +
      (P.sets > 1 ? ` × ${P.sets} copies = <b>${P.sheets} sheets</b>` : '') +
      (P.sheets > 20 ? `<span class="over">The most at one time is 20 sheets. Print in parts.</span>` : '')
    : '<b>No pages picked.</b> Use + on a page to print it.';
  el.classList.toggle('bad', P.sheets > 20 || !P.pages);
  card.dataset.none = P.pages ? '' : '1';
  card.dataset.over = P.sheets > 20 ? '1' : '';
  card.querySelector('.range').value = P.on.length === PICS[card.dataset.id].pages.length ? '' : rangeOf(P.on);   // saver uses this
}
function drawThumbs(card) {
  const id = card.dataset.id, info = PICS[id], box = card.querySelector('.thumbs');
  if (!box || !info || !info.pages || info.pages.length < 2) return;
  const c = counts(id), on = info.pages.filter(p => c[p.n] > 0).length;
  box.innerHTML = `<div class="tnote" role="status" aria-live="polite"></div>
    <div class="trow">${info.pages.map(p => `<div class="tp pc${c[p.n] ? '' : ' off'}" data-n="${p.n}">
      <button type="button" class="tpimg" aria-label="Page ${p.n}${p.blank ? ', blank' : ''}: ${c[p.n] ? c[p.n] + ' to print. Tap to skip' : 'skipped. Tap to print 1'}">
      <img loading="lazy" decoding="async" src="/api/file/${id}/p${p.n}.jpg" alt=""></button>
      <span class="tlab">Page ${p.n}${p.blank ? ' · blank' : ''}</span>
      <div class="tpc"><button type="button" class="tminus" aria-label="One less of page ${p.n}">&minus;</button>
      <span class="tn" aria-label="${c[p.n]} of page ${p.n}">${c[p.n]}</span>
      <button type="button" class="tplus" aria-label="One more of page ${p.n}">+</button></div></div>`).join('')}</div>${saverHtml(id, on)}`;
  box.hidden = false;
  card.querySelector('.pg').hidden = true;
  sumLine(card);
}
""" + s[b:]
s = sub(s, "const PICS = {}, SKIP = {}, SAVER = {};", "const PICS = {}, SKIP = {}, SAVER = {}, CNT = {};   // CNT: PAGES-12-21 copies per page")
s = sub(s, """  if (t.classList.contains('tp') && t.tagName === 'BUTTON') {   // THUMBS-12-21 (saver tiles are divs)
    const s = SKIP[id], n = +t.dataset.n; s.has(n) ? s.delete(n) : s.add(n); delete SAVER[id]; drawThumbs(card); return;
  }""", """  if (t.classList.contains('tpimg') || t.classList.contains('tminus') || t.classList.contains('tplus')) {   // PAGES-12-21
    const c = counts(id), n = +t.closest('.tp').dataset.n;
    c[n] = t.classList.contains('tpimg') ? (c[n] ? 0 : 1) : Math.max(0, Math.min(20, c[n] + (t.classList.contains('tplus') ? 1 : -1)));
    delete SAVER[id]; drawThumbs(card);
    const again = card.querySelector(`.tp[data-n="${n}"] .${[...t.classList].find(k => k.startsWith('t'))}`); if (again) again.focus();
    return;
  }""")
s = sub(s, """    const c = card.querySelector('.copies'); c.value = Math.max(1, Math.min(20, (+c.value || 1) + (t.classList.contains('more') ? 1 : -1)));
    return;""", """    const c = card.querySelector('.copies'); c.value = Math.max(1, Math.min(20, (+c.value || 1) + (t.classList.contains('more') ? 1 : -1)));
    sumLine(card); return;""")
s = sub(s, """    if (card.dataset.none === '1') { toast('Tap at least one page to print.'); return; }
    const {ok, j} = await window.pdPrint('/api/print', {id, range: card.querySelector('.range').value, copies: card.querySelector('.copies').value});""",
"""    if (card.dataset.none === '1') { toast('Use + on a page to print it.'); return; }
    if (card.dataset.over === '1') { toast('The most at one time is 20 sheets. Print in parts.'); return; }
    const {ok, j} = await window.pdPrint('/api/print', {id, ...plan(card).body, copies: card.querySelector('.copies').value});""")
s = sub(s, ".item .tp.off img{filter:grayscale(1)}", """.item .tp.off img{filter:grayscale(1)}
.item .tp.pc{width:112px;cursor:default;gap:4px}
.item .tp.pc .tpimg{padding:0;border:0;background:none;cursor:pointer;border-radius:4px}
.item .tp.pc .tlab{font-size:14px;font-weight:700}
.item .tpc{display:flex;align-items:center;gap:4px}
.item .tpc button{min-width:44px;min-height:44px;font-size:22px;font-weight:700;border-radius:10px;border:2px solid var(--btn-edge);background:var(--btn);color:var(--ink);cursor:pointer}
.item .tpc .tn{min-width:22px;text-align:center;font-size:20px;font-weight:700}
.item .tnote.bad{color:var(--bad)}
.item .tnote .over{display:block;font-weight:700;margin-top:4px}""")
s = sub(s, "const OPEN = new Set();", "$('#queue').addEventListener('input', e => { if (e.target.classList.contains('copies')) sumLine(e.target.closest('.item')); });   // PAGES-12-21\nconst OPEN = new Set();")
p.write_text(s); print("patched")
