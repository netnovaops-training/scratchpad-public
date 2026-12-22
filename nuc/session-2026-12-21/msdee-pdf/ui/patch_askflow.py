"""ASKFLOW-12-21 (Jason: "the ask needs a way to back out or finish or ask more prompts as a follow up"):
questions and answers stack as bubbles; Stop while it thinks; after an answer: Ask more (the next question carries
the last question + answer as context) or Done (clears it)."""
import shutil
B = "/home/user/archive-pd/2026-12-21/"
# --- Pi: follow-up context ---
p = "/home/user/print-dammit/bridge.py"; s = open(p, encoding="utf-8").read(); shutil.copy(p, B + "bridge.py.before-askflow")
a = "    keep = [{\"id\": r[\"id\"]"
b = ("    after = int(b.get(\"after\") or 0) if str(b.get(\"after\", \"\")).isdigit() else 0   # ASKFLOW-12-21 follow-up\n"
     "    prev = c.execute(\"select q, answer from asks where id=? and email=? and status='answered'\", (after, email)).fetchone() if after else None\n"
     "    if prev:\n"
     "        q = f\"(Earlier question: {prev['q'][-300:]} -- your answer: {(prev['answer'] or '')[:400]}) Follow-up: {q}\"\n"
     + a)
assert s.count(a) == 1; s = s.replace(a, b); open(p, "w", encoding="utf-8").write(s)
# --- browser ---
p = "/home/user/print-dammit/static/find.js"; s = open(p, encoding="utf-8").read(); shutil.copy(p, B + "find.js.before-askflow")
start = s.index("  async function ask() {"); end = s.index("  if (askq) {   // ASKIDEAS-12-21")
new = r'''  let lastAsk = 0, askRun = 0;   // ASKFLOW-12-21
  const chips = list => list.length ? `<div class="usual">${list.map(c =>
    `<button class="chip" data-id="${c.id}" data-page="${c.page}">📄 ${esc(c.title)} · page ${c.page}</button>`).join("")}</div>` : "";
  function bar(html) { askout.querySelector(".askbar")?.remove(); askout.insertAdjacentHTML("beforeend", `<div class="askbar">${html}</div>`); }
  function endTurn(box, html) {
    box.innerHTML = html;
    bar(`<button type="button" class="go askmore">💬 Ask more</button><button type="button" class="go askdone">✓ Done</button>`);
  }
  askout.addEventListener("click", e => {
    const t = e.target.closest("button"); if (!t) return;
    if (t.classList.contains("askstop")) { askRun++; const b = askout.querySelector(".bub.ai:last-of-type");
      if (b) b.textContent = "Stopped. Ask again any time."; bar(`<button type="button" class="go askdone">✓ Done</button>`); askq.focus(); }
    else if (t.classList.contains("askmore")) { askout.querySelector(".askbar")?.remove(); askq.value = ""; askq.placeholder = "Ask more about that…"; askq.focus(); }
    else if (t.classList.contains("askdone")) { askRun++; lastAsk = 0; askout.innerHTML = ""; askq.value = ""; askq.placeholder = "Ask another question…"; askq.focus(); }
  });
  async function ask() {
    const q = askq.value.trim(); if (q.length < 3) { askq.focus(); return; }
    const run = ++askRun; askout.querySelector(".askbar")?.remove(); askq.value = "";
    askout.insertAdjacentHTML("beforeend", `<div class="bub me">${esc(q)}</div><div class="bub ai answer" role="status">Thinking… this takes about 15 seconds.</div>`);
    const box = [...askout.querySelectorAll(".bub.ai")].pop();
    bar(`<button type="button" class="go askstop">✕ Stop</button>`); box.scrollIntoView({block: "nearest"});
    const r = await post("/api/ask", {q, with: WITH.join(","), after: lastAsk || undefined});
    if (run !== askRun) return;
    if (!r.id) { endTurn(box, esc(r.error || "That didn't go through. Try again.")); return; }
    const cards = r.cards || [];
    for (let i = 0; i < 60; i++) {
      await new Promise(ok => setTimeout(ok, 2000));
      if (run !== askRun) return;
      const a = await fetch("/api/ask/" + r.id).then(x => x.json()).catch(() => ({}));
      if (run !== askRun) return;
      if (a.status === "answered") {
        const used = (a.cites || []).map(n => cards[n - 1]).filter(Boolean); lastAsk = r.id;
        endTurn(box, `${esc(a.answer)}${chips(used.length ? used : cards.slice(0, 3))}`); return;
      }
      if (a.status === "failed") { endTurn(box, `I couldn't answer that one. Try the search box above.${chips(cards.slice(0, 3))}`); return; }
      if (i === 12 && a.status === "pending")
        box.innerHTML = `The home computer is asleep right now. Here are the papers that look closest:${chips(cards.slice(0, 3))}`;
    }
    if (run === askRun) endTurn(box, box.innerHTML);
  }
'''
s = s[:start] + new + s[end:]; open(p, "w", encoding="utf-8").write(s)
p = "/home/user/print-dammit/static/find.css"; s = open(p, encoding="utf-8").read(); shutil.copy(p, B + "find.css.before-askflow")
s += ("\n/* ASKFLOW-12-21 */ #askout{display:flex;flex-direction:column;gap:10px}"
      " #askout .bub{max-width:88%;padding:12px 16px;border-radius:18px;font-size:17px;line-height:1.45}"
      " #askout .bub.me{align-self:flex-end;background:var(--btn);border:2px solid var(--btn-edge);color:var(--ink);border-bottom-right-radius:6px}"
      " #askout .bub.ai{align-self:flex-start;border-bottom-left-radius:6px}"
      " #askout .askbar{display:flex;gap:10px;flex-wrap:wrap} #askout .askbar .go{flex:1 1 140px;min-height:48px}\n")
open(p, "w", encoding="utf-8").write(s); print("ok")
