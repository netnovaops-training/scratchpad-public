"""12-21 Jason, three asks in one pass (index.html = Mom / Casey / Jason pages, find.html = Find):
1. "when typing into either one of these boxes, they need to pull up and fade away the rest until they're clear ...
   for everyone's page ... fades in and out smoothly" -> typing focus mode.
2. "they need to be rounded like the rest of the boxes" -> one radius token for fields/buttons; no square focus ring
   inside the rounded search boxes.
3. "it would be nice to know what the toner level is ... a progression bar at the top in a theme color" (home only).
Also: the scan-ask "Send my ask" button shared id="askgo" with the Ask button, so it never worked -> askscango.
Tokens (design-system skill): --r-box 16px, --r-field 12px, --fade 320ms, --ease-out; prefers-reduced-motion = instant."""
from pathlib import Path

CSS = """
/* FOCUS-12-21 */
:root{--r-box:16px;--r-field:12px;--fade:320ms;--ease-out:cubic-bezier(.2,.8,.2,1)}
input,select,textarea,button{border-radius:var(--r-field)}
.chip,.usual button{border-radius:999px}
.sbox{border-radius:var(--r-box)}
.sbox input:focus,.sbox input:focus-visible{outline:none;box-shadow:none}
main>*,#find>*{transition:opacity var(--fade) var(--ease-out)}
body.typing main>:not(.keep),body.typing #find>:not(.keep){opacity:.06;pointer-events:none}
#tonerbar{display:flex;align-items:center;gap:10px;margin:0 0 12px;font-weight:700;color:var(--soft);font-size:16px}
#tonerbar .tb{flex:1;height:12px;border-radius:999px;background:var(--line);overflow:hidden}
#tonerbar .tb i{display:block;height:100%;border-radius:999px;background:var(--bolt);transition:width var(--fade) var(--ease-out)}
#tonerbar.low .tb i{background:var(--bad)}
@media (prefers-reduced-motion:reduce){main>*,#find>*,#tonerbar .tb i{transition:none}}
"""
JS = """
<script>/* FOCUS-12-21: typing focus mode. While a box has text: it moves to the top, the rest fades out. */
(() => {
  const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;
  const keepFor = { findq: ['#findq', '#fstatus', '#results', '#flike'], askq: ['#askwrap'] };
  let last = '';
  function set(id) {
    const el = id && document.getElementById(id), on = !!(el && el.value.trim());
    document.querySelectorAll('.keep').forEach(e => e.classList.remove('keep'));
    document.body.classList.toggle('typing', on);
    if (!on) { last = ''; return; }
    const find = document.getElementById('find'); if (find) find.classList.add('keep');
    keepFor[id].forEach(s => { const e = document.querySelector(s); if (e) (s === '#findq' ? e.closest('.sbox') : e).classList.add('keep'); });
    if (last !== id) {   // pull the box up once per typing session, not on every key
      last = id;
      const box = el.closest('.sbox') || el, y = box.getBoundingClientRect().top + scrollY - 12;
      if (Math.abs(y - scrollY) > 4) scrollTo({top: y, behavior: reduce ? 'auto' : 'smooth'});
    }
  }
  for (const id of ['findq', 'askq']) {
    const el = document.getElementById(id); if (!el) continue;
    el.addEventListener('input', () => set(id));
    el.addEventListener('search', () => set(id));
  }
  const x = document.getElementById('findx');
  if (x) x.addEventListener('click', () => setTimeout(() => set(null), 0));
})();
</script>"""

TONER_HTML = '<div id="tonerbar" hidden><span id="tonerlbl">Toner</span><div class="tb" role="progressbar" aria-label="Toner left" aria-valuemin="0" aria-valuemax="100"><i></i></div></div>'
TONER_JS = """
<script>/* TONER-12-21: always-visible toner level bar under the header (from /api/state) */
(async function toner() {
  try {
    const r = await fetch('/api/state', {headers: {'X-Requested-With': 'printdammit'}});
    const t = r.ok ? (await r.json()).printer.toner : null, bar = document.getElementById('tonerbar');
    if (t != null && bar) {
      bar.hidden = false; bar.classList.toggle('low', t <= 15);
      bar.querySelector('i').style.width = Math.max(2, Math.min(100, t)) + '%';
      bar.querySelector('[role=progressbar]').setAttribute('aria-valuenow', t);
      document.getElementById('tonerlbl').textContent = 'Toner ' + t + '%' + (t <= 15 ? ' (low)' : '');
    }
  } catch (e) {}
  setTimeout(toner, 300000);
})();
</script>"""

for f in ("static/index.html", "static/find.html"):
    p = Path(f); s = p.read_text()
    assert "FOCUS-12-21" not in s, f
    i = s.index("</style>"); s = s[:i] + CSS + s[i:]
    i = s.rindex("</body>") if "</body>" in s else len(s); s = s[:i] + JS + "\n" + s[i:]
    if f == "static/index.html":
        a = '<button class="go" id="askgo">&#128228; Send my ask</button>'
        assert s.count(a) == 1; s = s.replace(a, '<button class="go" id="askscango">&#128228; Send my ask</button>')
        a = "$('#askgo').onclick = async e => {\n  const b = e.currentTarget, to = [...document.querySelectorAll('#askto input:checked')]"
        assert s.count(a) == 1; s = s.replace(a, a.replace("$('#askgo')", "$('#askscango')"))
        a = '<header><img src="/icon-192.png" alt=""><h1>PRINT <b>DAMMIT</b></h1></header>'
        assert s.count(a) == 1; s = s.replace(a, a + "\n" + TONER_HTML)
        s = s[:s.rindex(JS)] + JS + TONER_JS + s[s.rindex(JS) + len(JS):]
    p.write_text(s); print("patched", f)
