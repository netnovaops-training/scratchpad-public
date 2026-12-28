// upload.js (job sites only): when you press an upload button, a menu opens first: make a resume or letter for this job, or choose your own file.
// It acts only on your own clicks, puts in only the paper you pick, and never presses Submit.
(() => {
  if (window.jobHelperUpload) return; window.jobHelperUpload = true;
  let pass = null, open = false;
  const live = () => !!chrome.runtime?.id, nap = ms => new Promise(r => setTimeout(r, ms));
  const ask = async m => { const r = await chrome.runtime.sendMessage(m); if (r?.error) throw new Error(r.error); if (!r) throw new Error("Job helper didn't answer. Refresh the page and try again."); return r.ok; };
  const read = () => { try { return readJob(); } catch { return null; } };
  const remember = () => { if (!live()) return; const job = read(); if (job?.sure) chrome.runtime.sendMessage({do: "seen", job}).catch(() => {}); };
  chrome.runtime.onMessage.addListener((m, from, reply) => { if (from.id === chrome.runtime.id && m?.do === "read") reply(read()); });
  addEventListener("load", () => setTimeout(remember, 2500));
  addEventListener("click", e => {
    if (e.isTrusted && /appl/i.test(e.target.closest?.("a,button,[role=button]")?.innerText || "")) remember();   // the next page often has no description
    const box = e.composedPath()[0];
    if (!(box instanceof HTMLInputElement) || box.type !== "file") return;
    if (pass === box) { pass = null; return; }
    if (!live() || !navigator.userActivation?.isActive || !takesPdf(box)) return;   // a photo box, or an old copy of this script: leave the site alone
    e.preventDefault(); e.stopImmediatePropagation(); if (!open) menu(box);
  }, true);
  const CSS = `:host{all:initial!important}dialog{box-sizing:border-box;width:min(420px,calc(100vw - 32px));max-height:calc(100dvh - 32px);overflow:auto;overscroll-behavior:contain;padding:20px;border:2px solid #000;border-radius:16px;font:16px/1.5 system-ui,sans-serif;text-align:start;color:#000;background:#fff}dialog::backdrop{background:rgb(0 0 0/.5)}
    h2{position:sticky;top:-20px;background:inherit;font-size:20px;line-height:1.25;margin:0 0 8px;text-wrap:balance}p{margin:0 0 12px;overflow-wrap:anywhere}b{font-weight:700}button{display:block;box-sizing:border-box;width:100%;min-height:52px;margin:0 0 12px;padding:8px 12px;font:inherit;font-weight:700;border:2px solid #000;border-radius:12px;background:#fff;color:#000;cursor:pointer}button.first{background:#000;color:#fff}button:focus-visible{outline:3px solid #0a58ca;outline-offset:2px}button:last-child{margin-bottom:0}
    @media (prefers-color-scheme:dark){dialog{background:#000;color:#fff;border-color:#fff}button{background:#000;color:#fff;border-color:#fff}button.first{background:#fff;color:#000}button:focus-visible{outline-color:#8ab4ff}}`;
  const NAME = {resume: "résumé", cover: "cover letter"};
  async function menu(box) {
    open = true; let gone = false;
    const host = document.createElement("div"), root = host.attachShadow({mode: "closed"}), css = document.createElement("style"), d = document.createElement("dialog"); css.textContent = CSS; d.setAttribute("aria-labelledby", "t"); root.append(css, d); document.documentElement.append(host); 
    // A page could lay something over the menu to trick you into a click. Chrome reports when the menu is truly visible; the paper buttons work only after half a second of that, and half a second after each change.
    let clear = 0, drawn = 0; const eye = new IntersectionObserver(es => { const x = es[es.length - 1]; clear = x.isVisible && x.intersectionRatio > .95 ? clear || performance.now() : 0; }, {threshold: [0, .5, .96, 1], trackVisibility: true, delay: 100}); eye.observe(d);
    const steady = () => clear && performance.now() - clear > 500 && performance.now() - drawn > 500 && innerWidth >= 280 && innerHeight >= 300;
    /** Asked again after the click, about the title and the very button pressed: an old answer, a queued click or a tiny frame must not count. */
    const seenNow = (...els) => new Promise(done => { const left = new Set(els), io = new IntersectionObserver(es => { for (const x of es) { if (!x.isVisible || x.intersectionRatio < .95) return end(false); left.delete(x.target); } if (!left.size) end(true); }, {threshold: [0, .95, 1], trackVisibility: true, delay: 100}), t = setTimeout(() => end(false), 1500), end = v => { clearTimeout(t); io.disconnect(); done(v); }; els.forEach(e => io.observe(e)); });
    const close = () => { eye.disconnect(); gone = true; open = false; if (d.open) d.close(); host.remove(); };
    d.addEventListener("close", close); for (const t of ["click", "keydown", "keyup", "keypress", "focusin", "pointerdown", "mousedown"]) host.addEventListener(t, e => e.stopPropagation());
    const own = ["Choose my own file", () => { close(); pass = box; box.click(); pass = null; }];
    /** Title, plain lines, then buttons. The first button is the main one. */
    const draw = (title, lines, buttons) => {
      const h = document.createElement("h2"); h.id = "t"; h.textContent = title;
      const ps = lines.filter(Boolean).map(x => { const p = document.createElement("p"); p.setAttribute("role", "status"); p.textContent = x; return p; });
      const bs = buttons.map(([t, f], i) => { const b = document.createElement("button"); b.type = "button"; b.textContent = t; if (!i) b.className = "first"; b.addEventListener("click", async e => {
        if (!e.isTrusted) return; if (f === own[1] || f === close) return f();   // your own file and Cancel give the page nothing
        const late = performance.now() - e.timeStamp > 1000, was = drawn, still = steady();
        if (still && !late && await seenNow(h, b)) { if (!gone && was === drawn && steady()) { drawn = performance.now(); f(); } return; }
        if ((!clear || still || innerWidth < 280 || innerHeight < 300) && !gone && was === drawn && !d.querySelector(".cover")) { const p = document.createElement("p"); p.className = "cover"; p.setAttribute("role", "alert"); p.textContent = "I can't be sure you can see this whole menu, so I stopped. Use the Job helper icon at the top of Chrome instead."; h.after(p); }
      }); return b; });
      d.replaceChildren(h, ...ps, ...bs); drawn = performance.now(); (bs[0] || d).focus(); return ps;
    };
    const fail = e => { if (!gone) draw("That didn't work", [e.message], [own, ["Close", close]]); };
    const put = async kind => {
      const f = await ask({do: "file", kind}); if (gone) return;
      if (!box.isConnected) return draw("The page changed", ["Your papers are saved. Close this and press upload again."], [["Close", close]]);
      const dt = new DataTransfer(); dt.items.add(new File([Uint8Array.from(atob(f.data), c => c.charCodeAt(0))], f.name, {type: "application/pdf"}));
      box.files = dt.files; for (const n of ["input", "change"]) box.dispatchEvent(new Event(n, {bubbles: true}));
      draw(`Your ${NAME[kind]} is in the box`, [`Check that ${f.name} shows on the page. You press Submit.`], [["Close", close]]);
    };
    const make = async kind => {
      const t0 = Date.now(), [p] = draw(`Making your ${NAME[kind]}`, ["Starting…"], [["Cancel", close]]);
      let r = await ask({do: "start"});
      while (r.wait && !gone) { if (Date.now() - t0 > 240000) throw new Error("This is taking too long. Close this and try again in a few minutes."); p.textContent = `About 20 seconds. ${Math.round((Date.now() - t0) / 1000)} so far.`; await nap(1500); if (!gone) r = await ask({do: "poll"}); }
      if (gone) return;
      const other = kind === "resume" ? "cover" : "resume";
      const ready = k => draw(`Your ${NAME[k]} is ready`, [`${r.title}, ${r.company}. Fit: ${r.match}%.`, r.missing && `Not proven yet: ${r.missing}`, r.about && `What workers say: ${r.about}.${r.watch.length ? ` Watch for: ${r.watch.join("; ").toLowerCase()}.` : ""}`],
        [["Put it in the upload box", () => put(k).catch(fail)], ["Read it first", () => ask({do: "read", kind: k}).catch(fail)], ["Download both", () => ask({do: "save"}).then(() => { if (!gone) { const p = document.createElement("p"); p.setAttribute("role", "status"); p.textContent = "Both are in Downloads."; d.querySelector("h2").after(p); } }).catch(fail)], [`Use the ${NAME[k === kind ? other : kind]} instead`, () => ready(k === kind ? other : kind)], ["Cancel", close]]);
      ready(kind);
    };
    draw("Job helper", ["Reading the job…"], [own, ["Cancel", close]]); d.showModal();
    try {
      const j = await ask({do: "job", job: read()}); if (gone) return;
      if (j.none) return draw("I can't see the job here", ["Open the job so its full description shows. Then come back and press upload again."], [own, ["Cancel", close]]);
      const kind = boxKind(box), order = kind === "cover" ? ["cover", "resume"] : ["resume", "cover"];
      draw("What do you want to upload?", [`For: ${j.title}, ${j.company}`, j.earlier && "This is the last job you had open. If it's the wrong one, open the right job first."], [...order.map(k => [`${j.have ? "Use my" : "Make my"} ${NAME[k]} for this job`, () => make(k).catch(fail)]), own, ["Cancel", close]]);
    } catch (e) { fail(e); }
  }
})();
