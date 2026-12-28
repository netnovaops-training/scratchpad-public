"""TORCH-12-21 (Jason): phone light while scanning, to cut shadows indoors / at night. The web only offers torch
on/off (no brightness level), so: a Light button, on by default where the phone has one, choice remembered."""
import shutil
p = "/home/user/print-dammit/static/cam.js"; s = open(p, encoding="utf-8").read()
shutil.copy(p, "/home/user/archive-pd/2026-12-21/cam.js.before-torch")
R = [
 ('<button class="go s2take">&#128248; Take it now</button>',
  '<button class="go s2take">&#128248; Take it now</button><button class="go s2light" hidden aria-pressed="true">&#128161; Light: on</button>'),
 ("      v.srcObject = stream; await v.play();\n",
  "      v.srcObject = stream; await v.play(); light();\n"),
 ("  function stop() {",
  "  async function light(flip) {   // TORCH-12-21\n"
  "    const tr = stream?.getVideoTracks()[0], b = d.querySelector(\".s2light\");\n"
  "    if (!tr || !(tr.getCapabilities?.() || {}).torch) { b.hidden = true; return; }\n"
  "    if (flip) localStorage.pdLight = localStorage.pdLight === \"off\" ? \"on\" : \"off\";\n"
  "    const on = localStorage.pdLight !== \"off\"; b.hidden = false;\n"
  "    try { await tr.applyConstraints({advanced: [{torch: on}]}); } catch {}\n"
  "    b.setAttribute(\"aria-pressed\", on); b.innerHTML = on ? \"&#128161; Light: on\" : \"&#128161; Light: off\";\n"
  "  }\n  function stop() {"),
 ('    if (t.classList.contains("s2take")) take();',
  '    if (t.classList.contains("s2take")) take();\n    else if (t.classList.contains("s2light")) light(true);'),
]
for a, b in R:
    assert s.count(a) == 1, a; s = s.replace(a, b)
open(p, "w", encoding="utf-8").write(s); print("ok")
