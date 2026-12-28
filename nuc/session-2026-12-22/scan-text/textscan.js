// textscan.js (12-22, Jason: "all I need is just the text of the paper ... process it in the camera phone as much as possible"). Scan to notes, text only:
// sweep (wand.js) or one picture (cam.js) -> a flat page in memory -> ocrworker.js reads it on this phone -> only the words are sent. The picture is dropped as soon as the words are in.
// A line it isn't sure of is marked [unclear]. You can scan the page again; if not, a small cut-out of just that line goes to the laptop at home, is read and deleted.
(() => {
  const V = (document.currentScript && new URL(document.currentScript.src).searchParams.get("v")) || "1", H = {"X-Requested-With": "printdammit"}, J = {...H, "Content-Type": "application/json"};
  const d = document.createElement("dialog"); d.id = "tscan"; d.setAttribute("aria-labelledby", "tsh");
  d.innerHTML = `<h2 id="tsh">Reading your page</h2><p class="tss" role="status" aria-live="polite"></p><div class="tst"></div>
    <div class="ntbtns"><button class="go tssave" type="button">Save the text</button><button class="go tsnext" type="button">Add another page</button><button class="go tsagain" type="button">Scan this page again</button><button class="go tsquit" type="button">Throw it away</button></div>`;
  document.body.append(d); const $ = s => d.querySelector(s), say = t => { $(".tss").textContent = t; };
  let W = null, wait = null, id = 0, pages = [], retake = null, busy = false, failed = "";
  function worker() {
    if (W) return; failed = ""; W = new Worker("/ocrworker.js?v=" + V);
    W.onmessage = e => { const m = e.data; if (m.t === "ready") return; if (m.t === "error" && !m.id) { failed = m.error; drop(); wait?.no(new Error(m.error)); wait = null; return; } if (!wait || m.id !== wait.id) return; const w = wait; wait = null; m.t === "page" ? w.ok(m) : w.no(new Error(m.error)); };
    W.onerror = e => { failed = e.message || "load"; drop(); wait?.no(new Error(failed)); wait = null; };
  }
  const drop = () => { W?.terminate(); W = null; };
  const read = bmp => new Promise((ok, no) => { wait?.no(new Error("stopped")); worker(); wait = {id: ++id, ok, no}; W.postMessage({t: "read", id, bmp}, [bmp]); });
  async function codes(c) { try { return "BarcodeDetector" in window ? (await new BarcodeDetector({formats: ["qr_code"]}).detect(c)).map(x => x.rawValue).filter(Boolean).slice(0, 10) : []; } catch { return []; } }
  const free = p => { if (p?.canvas) { p.canvas.width = p.canvas.height = 0; p.canvas = null; } };
  function forget() { for (const p of pages) free(p); pages = []; }
  /** Small pictures of only the unsure lines, for the laptop. Made before the page picture is dropped. */
  async function cutouts(p) {
    const out = []; for (const [i, l] of p.lines.entries()) { if (l.ok || out.length >= 12) continue; const z = Math.min(2, 2800 / (l.w + l.h * 2)), m = Math.round(l.h * .7), x = Math.max(0, l.x - m), y = Math.max(0, l.y - m), w = Math.min(p.canvas.width - x, l.w + 2 * m), h = Math.min(p.canvas.height - y, l.h + 2 * m), c = document.createElement("canvas"); c.width = Math.round(w * z); c.height = Math.round(h * z); c.getContext("2d").drawImage(p.canvas, x, y, w, h, 0, 0, c.width, c.height);   // twice the size: the laptop misread it at 1x, read it right at 2x
      const b = await new Promise(r => c.toBlob(r, "image/jpeg", .9)); c.width = c.height = 0; if (b && b.size < 300000) out.push({line: i, b}); } return out;
  }
  function draw() {
    const box = $(".tst"); box.replaceChildren(); let unsure = 0;
    pages.forEach((p, i) => { if (pages.length > 1) { const h = document.createElement("h3"); h.textContent = `Page ${i + 1}`; box.append(h); } const pre = document.createElement("pre"); for (const part of p.md.split(/(\[unclear\])/)) { if (part === "[unclear]") { unsure++; const m = document.createElement("mark"); m.textContent = "unclear"; pre.append(m); } else pre.append(part); } box.append(pre); });
    $("#tsh").textContent = "Check the words";
    say(!pages.at(-1)?.lines.length ? "No words were found on this page. Scan it again, closer and in better light." : unsure ? `${unsure === 1 ? "One line is" : unsure + " lines are"} unclear. Scan the page again, or save it and your laptop will take a second look at ${unsure === 1 ? "that line" : "those lines"}.` : "Read on this phone. The picture is not saved.");
    for (const b of d.querySelectorAll("button")) b.disabled = false; $(".tssave").disabled = !pages.some(p => p.lines.length); (unsure || !pages.at(-1)?.lines.length ? $(".tsagain") : $(".tssave")).focus();
  }
  async function page(canvas, again) {
    retake = again || retake; const p = {canvas, w: canvas.width, h: canvas.height, lines: [], md: "", qr: []}; d.open || d.showModal(); $("#tsh").textContent = "Reading your page"; $(".tst").replaceChildren(); for (const b of d.querySelectorAll("button")) b.disabled = !b.classList.contains("tsquit");
    say("Reading it on this phone. The first time takes longer, because the reader is being downloaded.");
    try { const [m, q] = await Promise.all([createImageBitmap(canvas).then(read), codes(canvas)]); if (!d.open) return free(p); Object.assign(p, {w: m.w, h: m.h, lines: m.lines, qr: q, bent: m.bent, ms: m.ms}); p.md = TextLayout.toMd(p); p.cut = m.bent ? [] : await cutouts(p); if (m.bent) p.cut = await cutouts({...p, canvas}); free(p); pages.push(p); draw(); }
    catch (x) { free(p); if (!d.open || x.message === "stopped") return; $("#tsh").textContent = "That didn't work"; say(failed ? "The reader could not load on this phone. Check your internet, then scan the page again." : "The page could not be read. Scan it again."); for (const b of d.querySelectorAll("button")) b.disabled = false; $(".tssave").disabled = !pages.length; $(".tsagain").focus(); }
  }
  async function save() {
    if (busy) return; busy = true; $(".tssave").disabled = true; say("Saving the text…");
    const body = {pages: pages.map(p => ({w: p.w, h: p.h, md: p.md, lines: p.lines.map(l => ({t: l.text, o: l.other || "", x: l.x, y: l.y, w: l.w, h: l.h, ok: l.ok}))})), qr: [...new Set(pages.flatMap(p => p.qr))]};
    const r = await fetch("/api/notes/text", {method: "POST", headers: J, body: JSON.stringify(body)}).catch(() => null), j = r ? await r.json().catch(() => ({})) : {};
    if (!r?.ok) { busy = false; $(".tssave").disabled = false; return say(j.error || "That did not save. Check your internet and press Save the text again. Nothing is lost."); }
    for (const [n, p] of pages.entries()) for (const c of p.cut || []) await fetch(`/api/notes/cutout?id=${j.id}&page=${n + 1}&line=${c.line}`, {method: "PUT", headers: H, body: c.b}).catch(() => null);
    busy = false; forget(); d.close(); window.pdNotes?.opened(j.id);
  }
  d.addEventListener("click", e => { const t = e.target.closest("button"); if (!t) return;
    if (t.classList.contains("tssave")) save();
    else if (t.classList.contains("tsnext")) { const f = retake; d.dataset.keep = "1"; d.close(); f?.(); }
    else if (t.classList.contains("tsagain")) { free(pages.at(-1)); if (!$(".tssave").dataset.err && $("#tsh").textContent === "Check the words") pages.pop(); const f = retake; d.dataset.keep = "1"; d.close(); f?.(); }
    else if (t.classList.contains("tsquit")) { if (pages.length && !confirm("Throw away these words?")) return; d.close(); } });
  d.addEventListener("close", () => { if (d.dataset.keep) delete d.dataset.keep; else { wait?.no(new Error("stopped")); wait = null; forget(); } });
  window.pdText = {page, warm() { worker(); }, start() { worker(); forget(); window.pdCam?.notesMode(); window.pdWand ? window.pdWand.start("letter", true) : window.pdCam?.notes(); }, get state() { return {pages: pages.length, pictures: pages.filter(p => p.canvas).length, ms: pages.at(-1)?.ms}; }};
})();
