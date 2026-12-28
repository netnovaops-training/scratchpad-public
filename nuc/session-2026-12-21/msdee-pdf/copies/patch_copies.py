"""patch_copies.py (12-22, plan Part 4.5 + 4.6): "Make copies" first in Print & scan, and an even Share grid.

- index.html: new #copybox at the top of #g-print (From the printer glass / From my phone or papers), then Scan, then Add.
  Glass = the scan box in copy mode; after Done the page's card opens with its copies box focused (the print guard and
  per-page counts still decide what prints). Phone/papers = pick a file or photo, or jump to the papers search.
- find.css: share sheet people as even tiles (ticked = filled), the other actions in an even 2-column grid.
Run on pat: python3 /tmp/patch_copies.py  (backups go to ~/archive-pd/2026-12-22/)
"""
import shutil
from pathlib import Path

S = Path.home() / "print-dammit/static"
BK = Path.home() / "archive-pd/2026-12-22"
BK.mkdir(parents=True, exist_ok=True)


def sub(text, old, new, n=1):
    assert text.count(old) == n, (old[:60], text.count(old))
    return text.replace(old, new)


ix = S / "index.html"
shutil.copy2(ix, BK / "index.html.before-copies")
t = ix.read_text(encoding="utf-8")
assert "COPIES-12-22" not in t, "already patched"

t = sub(t, '''<section class="group" id="g-print"><h2>Print &amp; scan</h2>
<button class="add" id="addbtn">+ Add something to print</button>
<input type="file" id="file" multiple hidden>
<button class="add" id="scanbtn" style="margin-top:10px">&#128224; Scan a paper</button>''',
'''<section class="group" id="g-print"><h2>Print &amp; scan</h2>
<div id="copybox" class="banner"><strong>&#128209; Make copies</strong>
  <div class="row"><button class="go" id="copyglass">&#128224; From the printer glass</button><button class="go" id="copyphone" aria-expanded="false" aria-controls="copypick">&#128241; From my phone or papers</button></div>
  <div class="row" id="copypick" hidden><button class="go" id="copyfile">&#128247; A photo or file</button><button class="go" id="copyfind">&#128269; Find it in my papers</button></div>
</div>
<button class="add" id="scanbtn" style="margin-top:10px">&#128224; Scan a paper</button>''')

t = sub(t, '''</details>
</section>
<section class="group" id="g-make">''', '''</details>
<button class="add" id="addbtn" style="margin-top:10px">+ Add something to print</button>
<input type="file" id="file" multiple hidden>
</section>
<section class="group" id="g-make">''')

t = sub(t, '''#scanbox .row{display:grid;''', '''#copybox{margin-bottom:4px}
#copybox .row,#scanbox .row{display:grid;''')
t = sub(t, '''#scanbox .row .go{min-height:52px;''', '''#copybox .row{margin-top:10px}
#copybox .row .go,#scanbox .row .go{min-height:52px;''')

t = sub(t, '''const SC = {id: null};
function scanReset(){ SC.id = null; ''', '''const SC = {id: null, copy: false}, SCANHOW = $('#scanhow').textContent;
function scanReset(){ SC.id = null; SC.copy = false; $('#scanhow').textContent = SCANHOW; ''')

t = sub(t, '''  if (!/Android|iPhone|iPad/i.test(navigator.userAgent)) $('#scandl').click();   // on a PC: download at once
};''', '''  if (SC.copy) return copyReady(SC.id);
  if (!/Android|iPhone|iPad/i.test(navigator.userAgent)) $('#scandl').click();   // on a PC: download at once
};
// COPIES-12-22: Make copies. Glass = scan in copy mode, then its card's copies box; the guard still checks the count.
async function copyReady(id){
  $('#scanbox').hidden = true; scanReset(); await state();
  for (let i = 0; i < 10; i++) {
    const c = document.querySelector('.item[data-id="' + id + '"]');
    if (c) { c.scrollIntoView({block: 'center'}); c.querySelector('.copies')?.focus(); toast('Pick how many copies, then tap Print.'); return; }
    await new Promise(r => setTimeout(r, 800)); await state();
  }
  toast('Find it in the list below, pick how many copies, then tap Print.');
}
$('#copyglass').onclick = () => {
  scanReset(); SC.copy = true; $('#scantitle').textContent = 'Copy from the glass';
  $('#scanhow').textContent = 'Put the paper face down on the glass, then tap From the glass.';
  $('#scanbox').hidden = false; $('#scanbox').scrollIntoView({block: 'center'});
};
$('#copyphone').onclick = () => { const p = $('#copypick'); p.hidden = !p.hidden; $('#copyphone').setAttribute('aria-expanded', String(!p.hidden)); };
$('#copyfile').onclick = () => $('#file').click();
$('#copyfind').onclick = () => { const q = $('#findq'); q.scrollIntoView({block: 'center'}); q.focus(); };''')

t = sub(t, 'href="/find.css?v=wd1221"', 'href="/find.css?v=cp1222"')
ix.write_text(t, encoding="utf-8")

fc = S / "find.css"
shutil.copy2(fc, BK / "find.css.before-copies")
c = fc.read_text(encoding="utf-8")
assert "SHAREGRID-12-22" not in c
c += '''
/* SHAREGRID-12-22: people as even tiles (ticked = filled); other actions in an even 2-column grid */
#sharesheet .sto{grid-template-columns:repeat(auto-fit,minmax(118px,1fr))}
#sharesheet .sto label{justify-content:center;border:2px solid var(--line);border-radius:12px;padding:8px;min-height:56px}
#sharesheet .sto label:has(input:checked){border-color:var(--bolt);background:var(--btn)}
#sharesheet .sto .go,#sharesheet .sout,#sharesheet .link{grid-column:1/-1}
#sharesheet .sgrid{grid-template-columns:repeat(auto-fit,minmax(170px,1fr))}
#sharesheet .sgrid>.sto{grid-column:1/-1}
'''
fc.write_text(c, encoding="utf-8")
print("patched index.html + find.css")
