"""patch_skillbank_ui.py (2026-12-03): "My skills" panel in index.html for career.py (Mom's skills bank)."""
from pathlib import Path

p = Path(__file__).resolve().parent.parent / "static" / "index.html"
s = p.read_text(encoding="utf-8")


def rep(a, b):
    global s
    assert s.count(a) == 1, a[:70]
    s = s.replace(a, b)


rep('.chip.on{border-color:var(--bolt);color:var(--bolt)}',
    '.chip.on{border-color:var(--bolt);color:var(--bolt)}\n'
    '#skills textarea{width:100%;min-height:110px;font:17px/1.4 system-ui,sans-serif;padding:12px;border-radius:12px;'
    'border:1px solid var(--line);background:#11141a;color:var(--ink);margin-top:8px}\n'
    '.sk{background:#11141a;border-radius:12px;padding:10px 12px;margin:8px 0}\n'
    '.sk q{display:block;color:var(--soft);font-size:14px;margin:4px 0 8px}\n'
    '.sk.yes{border-left:5px solid var(--ok)}')
rep('''  <button class="chip" id="camchip">&#128247; Photo of a paper</button>
</div>''', '''  <button class="chip" id="camchip">&#128247; Photo of a paper</button>
  <button class="chip" id="skillchip">&#11088; My skills</button>
</div>
<section id="skills" class="banner" hidden>
  <strong>My skills (for my resumes)</strong>
  <div class="meta">Tell me about a job you had or something you are good at. I will find your skills in your own
  words. Only the ones you say <b>Yes</b> to go on your resumes.</div>
  <textarea id="sktext" placeholder="Example: I drove the preschool van for 6 years, kept the kids safe, talked with parents every day, and kept the van logs."></textarea>
  <div class="row"><button class="go" id="skgo">Find my skills</button><button class="link" id="skclose">Close</button></div>
  <div id="sklist"></div>
</section>''')
rep("alertsSetup();", '''alertsSetup();
// My skills (career.py on the Pi, 2026-12-03): her words -> suggested skills (each with the words that show it);
// she keeps them with Yes, or Not me. Only Yes ones are used by "Fit my resume to a job".
async function skillsLoad(){
  const r = await fetch('/api/skillbank', {headers:H}); if (!r.ok) return;
  const rows = await r.json(), sug = rows.filter(x => x.status === 'suggested'), yes = rows.filter(x => x.status === 'confirmed');
  $('#sklist').innerHTML =
    (sug.length ? '<p><b>Is this you?</b></p>' + sug.map(x => '<div class="sk" data-id="' + esc(x.id) + '"><b>' + esc(x.skill) +
      '</b><q>' + esc(x.quote) + '</q><button class="go" data-st="confirmed">Yes, that is me</button> <button class="link" data-st="rejected">Not me</button></div>').join('') : '') +
    (yes.length ? '<p><b>My skills (' + yes.length + ')</b></p>' + yes.map(x => '<div class="sk yes" data-id="' + esc(x.id) + '"><b>' + esc(x.skill) +
      '</b> <button class="link" data-st="suggested">Undo</button></div>').join('') : '<p class="meta">No skills saved yet.</p>');
}
$('#skillchip').onclick = () => { $('#skills').hidden = false; skillsLoad(); $('#sktext').focus(); };
$('#skclose').onclick = () => { $('#skills').hidden = true; };
$('#skgo').onclick = async () => {
  const text = $('#sktext').value.trim(); if (text.length < 15) { toast('Tell me a little more first.'); return; }
  $('#skgo').disabled = true; toast('Finding your skills… this can take a minute.');
  try {
    const r = await fetch('/api/skillbank/add', {method:'POST', headers:{...H,'Content-Type':'application/json'}, body: JSON.stringify({text})});
    const j = await r.json().catch(() => ({}));
    if (!r.ok) toast(j.error || 'That did not work');
    else { toast(j.new.length ? 'Found ' + j.new.length + '. Tap Yes for the ones that are you.' : 'No new skills in that one. Try telling me more.'); $('#sktext').value = ''; }
  } finally { $('#skgo').disabled = false; skillsLoad(); }
};
$('#sklist').onclick = async e => {
  const b = e.target.closest('button[data-st]'); if (!b) return;
  const id = b.closest('.sk').dataset.id;
  await fetch('/api/skillbank/mark', {method:'POST', headers:{...H,'Content-Type':'application/json'}, body: JSON.stringify({id, status: b.dataset.st})});
  skillsLoad();
};''')
rep("if (!c || c.id === 'camchip') return;", "if (!c || c.id === 'camchip' || c.id === 'skillchip') return;")
p.write_text(s, encoding="utf-8", newline="\n")
print("patched")
