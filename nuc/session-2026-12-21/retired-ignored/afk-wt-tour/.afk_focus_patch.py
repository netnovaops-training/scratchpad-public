import sys
p = sys.argv[1]; raw = open(p, 'rb').read().decode('utf-8'); crlf = '\r\n' in raw; s = raw.replace('\r\n', '\n')
R = [('return `<h3 class="group">${esc(k)} (${l.length})</h3>` + l.slice(0, m)',
      'return `<h3 class="group" data-g="${esc(k)}">${esc(k)} (${l.length})</h3>` + l.slice(0, m)'),
     ('$("list").addEventListener("click", x => { const b = x.target.closest("button.more"); if (b) { st.open.add(b.dataset.g); list(); } });',
      '''$("list").addEventListener("click", x => { const b = x.target.closest("button.more"); if (!b) return;
  const k = b.dataset.g; st.open.add(k); list();
  // the tapped button is gone after the redraw: move focus to the first newly shown event, not the top of the page
  let n = [...$("list").querySelectorAll("h3.group")].find(h => h.dataset.g === k); for (let i = 0; i < 5 && n; i++) n = n.nextElementSibling;
  n?.querySelector("a")?.focus(); });''')]
for a, b in R:
    assert s.count(a) == 1, a[:50]; s = s.replace(a, b)
open(p, 'wb').write((s.replace('\n', '\r\n') if crlf else s).encode('utf-8')); print('patched', p)
