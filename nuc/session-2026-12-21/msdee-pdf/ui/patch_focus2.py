"""12-21 follow-up: the box only got part-way up (faded sections above still took room). Sections ABOVE the active
box now fold away (height -> 0, smooth) and unfold when cleared; sections below just fade. Reduced motion: instant."""
from pathlib import Path
NEWJS = """<script>/* FOCUS-12-21: typing focus mode. While a box has text: what is above it folds away (the box moves to the top),
   what is below fades out; clearing the box brings everything back. */
(() => {
  const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;
  const keepFor = { findq: ['#findq', '#fstatus', '#results', '#flike'], askq: ['#askwrap'] };
  const fold = el => { if (el.classList.contains('gone') || !el.offsetHeight) return;
    el.style.height = el.offsetHeight + 'px'; el.offsetHeight; el.classList.add('gone'); };
  const unfold = el => { if (!el.classList.contains('gone')) return;
    el.classList.remove('gone'); const h = el.scrollHeight; el.classList.add('gone'); el.offsetHeight;
    el.style.height = h + 'px'; el.classList.remove('gone');
    if (reduce) el.style.height = ''; else el.addEventListener('transitionend', () => { el.style.height = ''; }, {once: true}); };
  let last = '';
  function set(id) {
    const el = id && document.getElementById(id), on = !!(el && el.value.trim());
    if (on && last === id) return;
    document.querySelectorAll('.keep').forEach(e => e.classList.remove('keep'));
    document.querySelectorAll('.gone').forEach(unfold);
    document.body.classList.toggle('typing', on);
    last = on ? id : '';
    if (!on) return;
    const find = document.getElementById('find'); if (find) find.classList.add('keep');
    const kept = keepFor[id].map(s => { const e = document.querySelector(s); return e && (s === '#findq' ? e.closest('.sbox') : e); }).filter(Boolean);
    kept.forEach(e => e.classList.add('keep'));
    const first = kept[0];
    for (const box of [document.querySelector('main'), find]) {   // fold everything above the active box
      if (!box) continue;
      for (const c of box.children) {
        if (c === find || c.classList.contains('keep')) continue;
        if (c.compareDocumentPosition(first) & Node.DOCUMENT_POSITION_FOLLOWING) fold(c);
      }
    }
    scrollTo({top: 0, behavior: reduce ? 'auto' : 'smooth'});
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
ADDCSS = """main>*,#find>*{transition:opacity var(--fade) var(--ease-out),height var(--fade) var(--ease-out),margin var(--fade) var(--ease-out),padding var(--fade) var(--ease-out)}
.gone{height:0!important;opacity:0!important;margin-top:0!important;margin-bottom:0!important;padding-top:0!important;padding-bottom:0!important;border-width:0!important;overflow:hidden}
@media (prefers-reduced-motion:reduce){main>*,#find>*{transition:none}}
"""
for f in ("static/index.html", "static/find.html"):
    p = Path(f); s = p.read_text()
    a = s.index("<script>/* FOCUS-12-21"); b = s.index("</script>", a) + len("</script>")
    s = s[:a] + NEWJS + s[b:]
    m = "@media (prefers-reduced-motion:reduce){main>*,#find>*,#tonerbar .tb i{transition:none}}"
    assert s.count(m) == 1, f
    s = s.replace(m, m + "\n" + ADDCSS)
    p.write_text(s); print("patched", f)
