"""ASKBACK-12-21 (Jason: when the answer isn't needed any more, a way to clear the faded view and go back):
a "Back" button on the Ask card while the page is faded, and Done/Back both clear the talk, empty the box and
bring the page back (fade back in; reduced motion keeps the plain fade, no movement)."""
import shutil
B = "/home/user/archive-pd/2026-12-21/"
p = "/home/user/print-dammit/static/find.js"; s = open(p, encoding="utf-8").read(); shutil.copy(p, B + "find.js.before-askback")
R = [
 ('    else if (t.classList.contains("askdone")) { askRun++; lastAsk = 0; askout.innerHTML = ""; askq.value = ""; askq.placeholder = "Ask another question…"; askq.focus(); }',
  '    else if (t.classList.contains("askdone")) askBack(false);'),
 ('  async function ask() {',
  '  function askBack(top) {   // ASKBACK-12-21: clear the talk + box, leave the faded view\n'
  '    askRun++; lastAsk = 0; askout.innerHTML = ""; askq.value = ""; askq.placeholder = "Ask another question…";\n'
  '    askq.dispatchEvent(new Event("input", {bubbles: true})); document.body.classList.remove("typing", "asking");\n'
  '    (top ? $("#askwrap") : askq).scrollIntoView({block: "center"}); if (!top) askq.focus();\n'
  '  }\n'
  '  if (askq && $("#askwrap")) {\n'
  '    $("#askwrap").insertAdjacentHTML("afterbegin", `<button type="button" class="go askback">⬅ Back</button>`);\n'
  '    $("#askwrap .askback").addEventListener("click", () => askBack(true));\n'
  '    askq.addEventListener("focus", () => document.body.classList.add("asking"));\n'
  '  }\n'
  '  async function ask() {'),
]
for a, b in R:
    assert s.count(a) == 1, a[:60]; s = s.replace(a, b)
open(p, "w", encoding="utf-8").write(s)
p = "/home/user/print-dammit/static/find.css"; s = open(p, encoding="utf-8").read(); shutil.copy(p, B + "find.css.before-askback")
s += ("\n/* ASKBACK-12-21 */ #askwrap .askback{display:none;align-self:flex-start;min-height:48px;padding:8px 18px;margin:0 0 10px}"
      " body.typing #askwrap .askback,body.asking #askout:not(:empty)~* #askwrap .askback{display:inline-flex}"
      " #askwrap:has(#askout .bub) .askback{display:inline-flex}\n")
open(p, "w", encoding="utf-8").write(s)
p = "/home/user/print-dammit/static/index.html"; s = open(p, encoding="utf-8").read(); shutil.copy(p, B + "index.html.before-askback")
a = "@media (prefers-reduced-motion:reduce){main>*,#find>*,#tonerbar .tb i{transition:none}}"
b = "@media (prefers-reduced-motion:reduce){#tonerbar .tb i{transition:none}}   /* ASKBACK-12-21: the page fade stays (opacity only) */"
assert s.count(a) == 1; s = s.replace(a, b); open(p, "w", encoding="utf-8").write(s); print("ok")
