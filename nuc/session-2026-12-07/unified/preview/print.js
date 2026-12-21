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
    document.title = `Ticket No. ${P.id}`;
    // 12-08: lazy images below the fold never load in a headless print, so decode() waited forever (1060 timed out
    // on Gotenberg). Make them eager, and cap the whole wait at 10 s so one stuck picture cannot block a PDF.
    document.querySelectorAll("img[loading]").forEach(i => i.loading = "eager");
    const cap = new Promise(r => setTimeout(r, 10000));
    await Promise.race([document.fonts.ready, cap]);
    await Promise.race([Promise.all([...document.images].map(i => i.complete ? 0 : i.decode().catch(() => 0))), cap]);
  } catch (e) {
    document.body.insertAdjacentHTML("afterbegin", `<p class="pdf-foot">Print error: ${esc(e.message)}</p>`);
  } finally {
    window.status = "ready";
  }
})();
