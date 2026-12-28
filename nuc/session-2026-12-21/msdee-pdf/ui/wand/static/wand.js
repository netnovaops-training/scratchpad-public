/* WAND-12-21: "Wand scan" (Jason: sweep the phone over the page like a wand instead of one big picture).
   The guide: 6 boxes (2 across, 3 down) for a Letter page, taken top-left, top-right, middle-right, middle-left,
   bottom-left, bottom-right. The next box is lit on the camera view and on the small page map; it turns green and
   the phone buzzes when it's caught; the map fills in with what's been caught. A level bubble shows when the phone
   is flat. Lost? "Go back a little". "Use what I have" finishes early. Business card = 1 box (whole card in view).
   All the picture maths runs in wandworker.js (a Web Worker); this file only shows the camera, sends ~10 frames a
   second (requestVideoFrameCallback, frames dropped while the worker is busy) and draws the guide.
   The finished page goes into the normal scanner flow (window.pdCam.page in cam.js): flatten -> rescan check ->
   Use this page -> read -> review sheet. ?wanddebug=1 shows per-frame timings; ?wandinline=1 runs the maths on the
   page (for the speed test under Chrome's CPU throttle). */
(() => {
  const $ = s => document.querySelector(s), G = window.WandGrid, Q = new URLSearchParams(location.search);
  const DEBUG = Q.has("wanddebug"), INLINE = Q.has("wandinline");
  const VER = (document.currentScript && new URL(document.currentScript.src).searchParams.get("v")) || "1";
  const still = matchMedia("(prefers-reduced-motion: reduce)");
  const d = document.createElement("dialog"); d.id = "wand"; d.setAttribute("aria-label", "Wand scan");
  d.innerHTML = `<div class="wlive"><video playsinline muted autoplay></video><canvas class="wov" aria-hidden="true"></canvas>
    <p class="wcoach" role="status" aria-live="polite">Starting the camera…</p>
    <div class="wside"><canvas class="wmap" width="120" height="155" role="img" aria-label="Page map"></canvas><p class="wcount"></p></div>
    <div class="wlevel" hidden aria-hidden="true"><span></span></div>
    <pre class="wdbg" hidden></pre>
    <div class="wbtns"><button class="go wuse" disabled>&#10003; Use what I have</button><button class="go wcard" aria-pressed="false">&#129706; Business card</button><button class="go wshut">Close</button></div></div>`;
  document.body.append(d);
  const v = d.querySelector("video"), ov = d.querySelector(".wov"), ox = ov.getContext("2d"), coach = d.querySelector(".wcoach");
  const map = d.querySelector(".wmap"), mx = map.getContext("2d"), dbg = d.querySelector(".wdbg");
  let W = null, ready = false, stream = null, running = false, busy = false, fid = 0, lastSent = 0, sentAt = 0, dropped = 0;
  let kind = "letter", boxes = [], caught = new Set(), last = null, prevImg = null, holdMsg = 0, finishing = false;
  const T = {total: [], dec: [], gftt: [], orb: [], match: [], edge: [], grab: [], rtt: []};
  const dbgState = window.__wand = DEBUG ? {T, pieces: {}, res: null, page: null, errors: []} : null;
  const say = t => { if (coach.textContent !== t) coach.textContent = t; };
  const med = a => { if (!a.length) return 0; const s = [...a].sort((x, y) => x - y); return s[s.length >> 1]; };
  const push = (a, x) => { if (x != null) { a.push(x); if (a.length > 400) a.shift(); } };

  function worker() {   // a real Web Worker, or the same code on the page (?wandinline=1, or no worker support)
    if (W) return;
    if (!INLINE && window.Worker && window.OffscreenCanvas) {
      W = new Worker("/wandworker.js?v=" + VER); W.onmessage = e => got(e.data);
      W.onerror = e => { say("The wand can't start on this phone. Use Scan with camera instead."); dbgState?.errors.push(String(e.message)); };
      return;
    }
    const add = src => new Promise(r => { const s = document.createElement("script"); s.src = src; s.onload = r; document.head.append(s); });
    const q = []; W = {postMessage: m => (window.WandWorker ? setTimeout(() => window.WandWorker.handle(m)) : q.push(m))};
    (async () => {
      if (!window.cv && !document.querySelector("script[data-cv]")) { const s = document.createElement("script"); s.src = "/opencv.js?v=4100"; s.dataset.cv = "1"; document.head.append(s); }
      await add("/wandworker.js?v=" + VER); window.WandWorker.out = m => setTimeout(() => got(m));
      q.splice(0).forEach(m => window.WandWorker.handle(m));
    })();
  }

  async function start(k) {
    kind = k || kind; boxes = G.boxes(kind); caught = new Set(); last = null; prevImg = null; finishing = false; busy = false;
    d.open || d.showModal(); d.dataset.kind = kind; d.querySelector(".wuse").disabled = true;
    d.querySelector(".wcard").setAttribute("aria-pressed", kind === "card"); d.querySelector(".wcard").innerHTML = kind === "card" ? "&#128196; Full page" : "&#129706; Business card";
    dbg.hidden = !DEBUG; worker(); W.postMessage({t: "start", kind, debug: DEBUG}); drawMap(); say(ready ? first() : "Getting the wand ready…");
    if (!navigator.mediaDevices?.getUserMedia) return say("No camera here. Use Scan with camera instead.");
    try {
      stream = stream || await navigator.mediaDevices.getUserMedia({audio: false, video: {facingMode: {ideal: "environment"}, width: {ideal: 1920}, height: {ideal: 1080}, resizeMode: "none"}});
      v.srcObject = stream; await v.play();
      const tr = stream.getVideoTracks()[0];   // phone light + keep focusing (same light choice as the camera scanner)
      tr.applyConstraints({advanced: [{torch: localStorage.pdLight !== "off"}, {focusMode: "continuous"}]}).catch(() => {});
    } catch { stop(); return say("No camera here. Use Scan with camera instead."); }
    if (!running) { running = true; loop(); }
  }
  const first = () => kind === "card" ? "Fit the whole card in view, a hand above it" : "Point the phone at the top-left corner of the paper, a hand above it";
  function stop() { running = false; stream?.getTracks().forEach(t => t.stop()); stream = null; v.srcObject = null; ox.clearRect(0, 0, ov.width, ov.height); }
  function loop() { if (!running) return; v.requestVideoFrameCallback ? v.requestVideoFrameCallback(tick) : setTimeout(() => tick(performance.now()), 33); }
  function tick(now) {
    loop();
    if (!ready || finishing || !v.videoWidth) return;
    if (busy) { dropped++; return; }
    if (now - lastSent < 66) return;   // up to ~15 a second; the worker sets the real pace
    busy = true; lastSent = now; const t0 = performance.now();
    createImageBitmap(v).then(bmp => { push(T.grab, performance.now() - t0); sentAt = performance.now(); W.postMessage({t: "frame", bmp, id: ++fid}, [bmp]); })
      .catch(() => { busy = false; });
  }

  function got(m) {
    if (m.t === "ready") { ready = true; if (d.open && !caught.size) say(first()); return; }
    if (m.t === "error") { busy = false; dbgState?.errors.push(m.error); return; }
    if (m.t === "page") return handOff(m);
    if (m.t !== "res" || m.wait) { busy = false; return; }
    busy = false; push(T.rtt, performance.now() - sentAt);
    if (m.ms) for (const k of ["total", "dec", "gftt", "orb", "match", "edge"]) push(T[k], m.ms[k]);
    last = m; if (dbgState) { dbgState.res = m; if (m.dbg) dbgState.pieces[m.dbg.n] = m.dbg; }
    if (m.preview) prevImg = m.preview;
    if (m.caught) {
      caught.add(m.caught); navigator.vibrate?.(60); holdMsg = performance.now() + 900;
      say(kind === "card" ? "Got it!" : `Got it! ${caught.size} of ${boxes.length}`); d.querySelector(".wuse").disabled = false;
    }
    if (m.page) return handOff({w: m.page.bmp.width, h: m.page.bmp.height, bmp: m.page.bmp, quad: m.page.quad});
    if (m.done && !finishing) { finishing = true; say("All caught! Putting the page together…"); W.postMessage({t: "finish"}); }
    if (!m.caught && !finishing && performance.now() > holdMsg) say(words(m));
    drawMap(); drawLive(); if (DEBUG) showDebug();
  }
  function words(m) {
    if (kind === "card") return m.found ? "Hold still…" : first();
    if (m.lost >= 3) return "Go back a little. I lost my place.";
    if (!caught.size) return m.found ? "Hold still…" : first();
    if (m.need) return "Hold still…";
    const nb = boxes[m.next - 1]; return nb ? G.where(nb, boxes[nb.n - 2]) : "Hold still…";
  }
  function handOff(m) {
    if (m.none) { finishing = false; return say("Nothing caught yet. " + first()); }
    let c = document.createElement("canvas"); c.width = m.w; c.height = m.h; const x = c.getContext("2d");
    if (m.bmp) { x.drawImage(m.bmp, 0, 0); m.bmp.close?.(); } else x.putImageData(new ImageData(m.data, m.w, m.h), 0, 0);
    if (dbgState) dbgState.page = {w: m.w, h: m.h, exact: m.exact, miss: m.miss, foot: m.foot, ms: m.ms, pieces: m.pieces, quad: m.quad, q: m.q, adjust: m.adjust};
    const k = kind; stop(); d.close();
    if (!window.pdCam) return;
    window.pdCam.page(c, m.quad || null, () => start(k));
    if (m.miss > 0.02) (window.toast || alert)("A little of the page was missed. If words are missing, tap Take it again.");
  }

  /* ---------- drawing ---------- */
  function drawMap() {
    const w = map.width, h = Math.round(w * (kind === "card" ? 4 / 7 : 22 / 17)); if (map.height !== h) map.height = h;
    mx.fillStyle = "#3a3a3a"; mx.fillRect(0, 0, w, h); mx.fillStyle = "#f4f4f4"; mx.fillRect(2, 2, w - 4, h - 4);
    if (prevImg) { const t = new OffscreenCanvas(prevImg.w, prevImg.h); t.getContext("2d").putImageData(new ImageData(prevImg.data, prevImg.w, prevImg.h), 0, 0); mx.drawImage(t, 2, 2, w - 4, h - 4); }
    const nb = last ? last.next : 1;
    for (const b of boxes) {
      const x = 2 + b.u0 * (w - 4), y = 2 + b.v0 * (h - 4), bw = (b.u1 - b.u0) * (w - 4), bh = (b.v1 - b.v0) * (h - 4);
      if (caught.has(b.n)) { mx.fillStyle = "rgba(40,170,80,.35)"; mx.fillRect(x, y, bw, bh); }
      mx.lineWidth = b.n === nb ? 3 : 1; mx.strokeStyle = caught.has(b.n) ? "#1e8a45" : b.n === nb ? "#ffcc00" : "rgba(0,0,0,.35)"; mx.strokeRect(x + 1, y + 1, bw - 2, bh - 2);
    }
    if (last && last.foot) { mx.strokeStyle = "#7c5cbf"; mx.lineWidth = 2; mx.beginPath(); last.foot.forEach((p, i) => mx[i ? "lineTo" : "moveTo"](2 + p.x * (w - 4), 2 + p.y * (h - 4))); mx.closePath(); mx.stroke(); }
    d.querySelector(".wcount").textContent = `${caught.size} of ${boxes.length}`;
    map.setAttribute("aria-label", `Page map: ${caught.size} of ${boxes.length} parts caught`);
  }
  function drawLive() {   // the page outline and the next box, drawn onto the camera view
    const r = v.getBoundingClientRect(); if (ov.width !== Math.round(r.width)) { ov.width = Math.round(r.width); ov.height = Math.round(r.height); }
    ox.clearRect(0, 0, ov.width, ov.height); if (!last || !last.G || !v.videoWidth) return;
    const inv = G.inv(last.G); if (!inv) return;
    const k = v.videoWidth / last.wh[0], s = Math.max(r.width / v.videoWidth, r.height / v.videoHeight), dx = (r.width - v.videoWidth * s) / 2, dy = (r.height - v.videoHeight * s) / 2;
    const P = (u, w) => { const p = G.ap(inv, u, w); return {x: dx + p.x * k * s, y: dy + p.y * k * s}; };
    const rect = (b, fill, stroke, lw) => { const q = [P(b.u0, b.v0), P(b.u1, b.v0), P(b.u1, b.v1), P(b.u0, b.v1)];
      ox.beginPath(); q.forEach((p, i) => ox[i ? "lineTo" : "moveTo"](p.x, p.y)); ox.closePath(); if (fill) { ox.fillStyle = fill; ox.fill(); } if (stroke) { ox.lineWidth = lw; ox.strokeStyle = stroke; ox.stroke(); } };
    const col = getComputedStyle(document.body).getPropertyValue("--bolt").trim() || "#7c5cbf";
    ox.shadowColor = col; ox.shadowBlur = still.matches ? 0 : 14; rect({u0: 0, v0: 0, u1: 1, v1: 1}, null, col, 4);
    for (const b of boxes) if (caught.has(b.n)) rect(b, "rgba(40,170,80,.18)", null, 0);
    const nb = boxes[last.next - 1]; if (nb) rect(nb, "rgba(255,204,0,.12)", "#ffcc00", 5);
    ox.shadowBlur = 0;
  }
  function showDebug() {
    const f = a => med(a).toFixed(1);
    dbg.textContent = `worker ${f(T.total)} ms (read ${f(T.dec)}, corners ${f(T.gftt)}, track ${f(T.match)}, edges ${f(T.edge)}, orb ${f(T.orb)})\ngrab ${f(T.grab)}  round trip ${f(T.rtt)}\nframes ${T.total.length}  dropped ${dropped}  sharp ${last?.sharp} ${last?.sharpOK ? "ok" : ""}\n` +
      `inliers ${last?.inl ?? "-"} ${last?.how ?? ""}  cov ${last?.cov ?? "-"}  edges ${(last?.edges || []).join(",")}  corners ${(last?.corners || []).join(",")}`;
  }

  /* ---------- level bubble (phone flat over the paper) ---------- */
  const lvl = d.querySelector(".wlevel"), dot = lvl.querySelector("span");
  addEventListener("deviceorientation", e => {
    if (!d.open || e.beta == null) return; lvl.hidden = false;
    const bx = Math.max(-1, Math.min(1, e.gamma / 20)), by = Math.max(-1, Math.min(1, e.beta / 20));
    dot.style.transform = `translate(${bx * 22}px, ${by * 22}px)`; lvl.classList.toggle("flat", Math.abs(e.beta) < 6 && Math.abs(e.gamma) < 6);
  });

  d.addEventListener("click", e => {
    const t = e.target.closest("button"); if (!t) return;
    if (t.classList.contains("wshut")) { stop(); d.close(); }
    else if (t.classList.contains("wuse") && !finishing) { finishing = true; say("Putting the page together…"); W.postMessage({t: "finish"}); }
    else if (t.classList.contains("wcard")) start(kind === "card" ? "letter" : "card");
  });
  d.addEventListener("close", stop);
  $("#wandchip")?.addEventListener("click", () => { window.pdCam?.fresh(); start("letter"); });
  window.pdWand = {start};
})();
