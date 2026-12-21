/* print.js - print mode of the Tickets app (2026-12-08, Jason: "not have the information cut off and allow the page of
   an 8x11 to be formatted neatly"). Runs INSIDE the Pi's Chromium (Gotenberg), not in a browser tab:
   index.html here is the app page with data.js + ticket-data.js (window.PRINT = {id, share, made}; DATA.full[id] =
   the same JSON the app gets from api/ticket/<No.>) + this file. It draws the ticket with the app's own drawTicket(),
   opens every section, removes what a printed page cannot use (buttons, tabs, inputs), and in share mode also what a
   shared copy must not hold (Ask Hermes, "Your note" / Ask / Hermes / Prev log lines, the note box, the AI file).
   The Letter layout itself is the html.print block in app.css. Gotenberg waits for window.status === "ready".
   OUTCOME 2026-12-08: see D:\scratchpad\nuc\session-2026-12-08\print\README.md. */
(async () => {
  const P = window.PRINT || {}, tk = $("#tk");
  try {
    D.live = true;
    drawTicket(P.id);
    tk.dataset.id = P.id; $(".app").hidden = true; tk.hidden = false;
    tk.querySelectorAll(".sec").forEach(s => { s.classList.add("open"); const sb = s.querySelector(".sb"); if (sb) sb.inert = false;
      s.querySelector(".sh")?.setAttribute("aria-expanded", "true"); });
    tk.querySelectorAll(".peek").forEach(p => p.classList.add("full"));
    const rm = tk.querySelector(".rmore"); if (rm && rm.getAttribute("aria-expanded") !== "true") try { toggleSix(rm); } catch {}
    const ts = tk.querySelector("#tp-s");
    if (ts && ts.querySelector("img")) { ts.hidden = false; ts.insertAdjacentHTML("afterbegin", `<h2 class="print-h">Screenshots</h2>`); }
    else ts?.remove();
    if (P.share) {
      tk.querySelector("#note")?.parentElement?.remove();
      tk.querySelectorAll('[data-sec="ask"],[data-sec="ai"],[data-nk],[data-note]').forEach(e => e.remove());
      tk.querySelectorAll(".log li").forEach(li => { if (["Your note", "Ask", "Hermes", "Prev"].includes(li.querySelector("b")?.textContent?.trim())) li.remove(); });
    }
    tk.querySelectorAll(".bar-top,.ttabs,textarea,input,select,.peekb,.rmore,.btools,dialog").forEach(e => e.remove());
    tk.querySelectorAll("a,button,span").forEach(a => { if (/^Open ticket$/i.test(a.textContent.trim())) a.remove(); });
    tk.querySelectorAll("button").forEach(b => { const s = document.createElement("span"); s.className = b.className; s.innerHTML = b.innerHTML; b.replaceWith(s); });
    tk.querySelectorAll("a[href]").forEach(a => { if (!/^https?:/i.test(a.getAttribute("href"))) a.removeAttribute("href"); });   // app links go nowhere on paper
    tk.insertAdjacentHTML("beforeend", `<p class="pdf-foot">Ticket No. ${esc(P.id)} &middot; ${P.share ? "shared copy" : "printed"} ${esc(P.made || "")}${P.share ? " &middot; notes and Hermes answers left out" : ""}</p>`);
    // 12-08: footer.html (Gotenberg) prints document.title on every page, so it holds the ticket's number and title.
    document.title = `Ticket No. ${P.id} · ${(tk.querySelector("h1")?.textContent || "").trim()}`;
    // 12-08: lazy images below the fold never load in a headless print, so decode() waited forever (1060 timed out
    // on Gotenberg). Make them eager, and cap the whole wait at 10 s so one stuck picture cannot block a PDF.
    document.querySelectorAll("img[loading]").forEach(i => i.loading = "eager");
    const cap = new Promise(r => setTimeout(r, 10000));
    await Promise.race([document.fonts.ready, cap]);
    await Promise.race([Promise.all([...document.images].map(i => i.complete ? 0 : i.decode().catch(() => 0))), cap]);
    paginate(tk);
  } catch (e) {
    document.body.insertAdjacentHTML("afterbegin", `<p class="pdf-foot">Print error: ${esc(e.message)}</p>`);
  } finally {
    window.status = "ready";
  }
})();

/* paginate(tk) - 2026-12-08, Jason: "I do need headers for each div so I know what the frame is but put part 1 of x".
   Lays the cards out on Letter pages BEFORE Chromium prints: html.print body is 720 px wide, the same as the printed
   column, so the heights measured here are the printed ones. A card that fits on the page stays; one that fits on a
   page but not in the space left starts a new page; one taller than a page is cut into separate cards, each with
   the card's header and "part i of n", cut only between whole items (log lines, findings, ticket cards, rows, lines of
   the AI file). PAGE_H = 10 in (Letter minus 0.5 in margins) less 30 px slack for margins Chromium keeps at a forced break.
   OUTCOME: see D:\scratchpad\nuc\session-2026-12-08\print\NOTES.txt. */
function paginate(tk){
  const PAGE_H = 960 - 30, MIN_ROOM = 250, KEEP = 150;
  const top = e => e.getBoundingClientRect().top + scrollY, bot = e => e.getBoundingClientRect().bottom + scrollY;
  const ATOM = /^(LI|P|TR|FIGURE|IMG|SVG|DT|DD|H1|H2|H3|H4|CANVAS|TABLE)$/i;
  const atomic = n => ATOM.test(n.tagName) || n.matches(".card,.tile") || n.getBoundingClientRect().height <= KEEP ||
    [...n.childNodes].some(c => c.nodeType === 3 && c.textContent.trim());
  // the AI file is one <pre>: wrap each line in a span so it can be cut between lines
  tk.querySelectorAll("pre").forEach(p => { if (p.children.length || p.getBoundingClientRect().height <= PAGE_H / 2) return;
    const lines = p.textContent.split("\n"); p.textContent = "";
    lines.forEach((l, i) => { const s = document.createElement("span"); s.textContent = l + (i < lines.length - 1 ? "\n" : ""); p.append(s); }); });
  // move everything of node below cutY into a shallow copy of node; null = cannot cut (caller moves node whole)
  function cut(node, cutY){
    if (node.tagName !== "PRE" && atomic(node)) return null;
    const kids = [...node.children].filter(k => k.getBoundingClientRect().height > 0);
    const i = kids.findIndex(k => bot(k) > cutY);
    if (i < 0) return null;
    let part = top(kids[i]) < cutY - 40 ? cut(kids[i], cutY) : null, from = part ? i + 1 : i;
    if (!part && kids[from]?.tagName === "DD" && from > 0) from--;        // keep a label with its value
    if (!part && from === 0) return null;
    const rest = node.cloneNode(false);
    if (part) rest.append(part);
    kids.slice(from).forEach(k => rest.append(k));
    return rest;
  }
  function splitSec(sec, cutY){
    const sb = sec.querySelector(":scope>.sb"); if (!sb) return null;
    const restSb = cut(sb, cutY - 24); if (!restSb) return null;        // 24 = the card's bottom padding
    const rest = sec.cloneNode(false);
    [...sec.children].forEach(c => { if (c !== sb) rest.append(c.cloneNode(true)); });   // header + art
    rest.append(restSb);
    return rest;
  }
  const secs = () => [...tk.querySelectorAll(".sec")].filter(s => !s.parentElement.closest(".sec"));
  let pageTop = 0;
  for (let i = 0; i < secs().length; i++){
    const s = secs()[i]; s.dataset.grp ||= "g" + i;
    while (top(s) - pageTop >= PAGE_H) pageTop += PAGE_H;               // something before it filled pages
    if (bot(s) - pageTop <= PAGE_H) continue;                            // fits where it is
    const h = bot(s) - top(s);
    if (h <= PAGE_H || pageTop + PAGE_H - top(s) < MIN_ROOM){ s.style.breakBefore = "page"; pageTop = top(s); }
    if (h <= PAGE_H) continue;                                           // whole on the new page
    const rest = splitSec(s, pageTop + PAGE_H);
    if (!rest) continue;                                                 // no clean cut: Chromium splits it
    s.after(rest); rest.style.breakBefore = "page"; pageTop = top(rest);
  }
  const groups = {};
  secs().forEach(s => (groups[s.dataset.grp] ||= []).push(s));
  Object.values(groups).forEach(g => { if (g.length > 1) g.forEach((s, k) => s.querySelector("h2 .t")?.insertAdjacentHTML("beforeend",
    `<span class="partno"> · part ${k + 1} of ${g.length}</span>`)); });
}
