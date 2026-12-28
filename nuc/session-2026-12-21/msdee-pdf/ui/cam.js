/* Camera scanner + review before print (CAM-12-21; replaces snap.js). Jason: "like a camera scanner wand ... the data
   fills in the blanks on the go ... review it and edit it first, then if I like it save and print".
   1. Scanner: live camera; the paper's edges are found two ways at once (a light finder every frame, and OpenCV when
      it has loaded: OpenCV wins when it sees a 4-corner page). A glowing outline sits on the page and a "wand" light
      sweeps over it; when the phone is steady it takes the picture by itself. The page is flattened (perspective
      fix) and cleaned (grey, white paper). Corners can be dragged. Several pages = one scan.
   2. Review sheet: OCR words first (pat), then the AI fills the fields live as it reads; everything is editable and
      the page preview follows her typing. Nothing prints or saves until Save / Save and print.
   Also used by "Make it nicer" / Summary on any card (window.pdReview.fromItem). Reduced motion = no sweep. */
(() => {
  const $ = s => document.querySelector(s), H = {"X-Requested-With": "printdammit"}, J = {...H, "Content-Type": "application/json"};
  const still = matchMedia("(prefers-reduced-motion: reduce)");
  const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}[c]));
  const toast = m => (window.toast ? window.toast(m) : alert(m));

  /* ---------- page finding ---------- */
  function order(p) {   // [tl, tr, br, bl]
    const s = p.map(q => q.x + q.y), d = p.map(q => q.x - q.y);
    return [p[s.indexOf(Math.min(...s))], p[d.indexOf(Math.max(...d))], p[s.indexOf(Math.max(...s))], p[d.indexOf(Math.min(...d))]];
  }
  function area(q) { let a = 0; for (let i = 0; i < 4; i++) { const p = q[i], r = q[(i + 1) % 4]; a += p.x * r.y - r.x * p.y; } return Math.abs(a) / 2; }
  function lightFind(img, w, h) {   // brightest big blob (paper) -> its 4 extreme corners
    const n = w * h, L = new Uint8Array(n), hist = new Uint32Array(256);
    for (let i = 0; i < n; i++) { const v = (img[i * 4] * 77 + img[i * 4 + 1] * 150 + img[i * 4 + 2] * 29) >> 8; L[i] = v; hist[v]++; }
    let sum = 0, sb = 0, wb = 0, best = 0, th = 128; for (let i = 0; i < 256; i++) sum += i * hist[i];
    for (let t = 0; t < 256; t++) { wb += hist[t]; if (!wb) continue; const wf = n - wb; if (!wf) break; sb += t * hist[t];
      const mb = sb / wb, mf = (sum - sb) / wf, v = wb * wf * (mb - mf) ** 2; if (v > best) { best = v; th = t; } }
    const lab = new Int32Array(n).fill(-1), st = new Int32Array(n); let bestN = 0, bestId = -1, id = 0;
    for (let i = 0; i < n; i++) {
      if (L[i] <= th || lab[i] >= 0) continue;
      let top = 0, cnt = 0; st[top++] = i; lab[i] = id;
      while (top) { const j = st[--top]; cnt++; const x = j % w, y = (j / w) | 0;
        for (const k of [x > 0 ? j - 1 : -1, x < w - 1 ? j + 1 : -1, y > 0 ? j - w : -1, y < h - 1 ? j + w : -1])
          if (k >= 0 && lab[k] < 0 && L[k] > th) { lab[k] = id; st[top++] = k; } }
      if (cnt > bestN) { bestN = cnt; bestId = id; } id++;
    }
    if (bestN < n * 0.15) return null;
    let tl = null, tr = null, br = null, bl = null;
    for (let i = 0; i < n; i++) { if (lab[i] !== bestId) continue; const x = i % w, y = (i / w) | 0, s = x + y, d = x - y;
      if (!tl || s < tl.s) tl = {x, y, s}; if (!br || s > br.s) br = {x, y, s}; if (!tr || d > tr.d) tr = {x, y, d}; if (!bl || d < bl.d) bl = {x, y, d}; }
    const q = [tl, tr, br, bl].map(p => ({x: p.x / w, y: p.y / h}));
    return area(q) > 0.12 ? q : null;
  }
  let cvReady = false;
  function loadCv() {   // OpenCV (10 MB, once; the browser keeps it): better edges on busy backgrounds
    if (window.cv || document.querySelector("script[data-cv]")) return;
    const s = document.createElement("script"); s.src = "/opencv.js?v=4100"; s.async = true; s.dataset.cv = "1";
    s.onload = async () => { try { if (window.cv instanceof Promise) window.cv = await window.cv;
      if (window.cv.Mat) cvReady = true; else window.cv.onRuntimeInitialized = () => { cvReady = true; }; } catch {} };
    document.head.append(s);
  }
  function cvFind(id) {
    const cv = window.cv, src = cv.matFromImageData(id), g = new cv.Mat(), e = new cv.Mat(), cs = new cv.MatVector(), hi = new cv.Mat();
    let q = null;
    try {
      cv.cvtColor(src, g, cv.COLOR_RGBA2GRAY); cv.GaussianBlur(g, g, new cv.Size(5, 5), 0); cv.Canny(g, e, 40, 120);
      cv.dilate(e, e, cv.Mat.ones(3, 3, cv.CV_8U)); cv.findContours(e, cs, hi, cv.RETR_EXTERNAL, cv.CHAIN_APPROX_SIMPLE);
      let best = 0;
      for (let i = 0; i < cs.size(); i++) { const c = cs.get(i), a = cv.contourArea(c);
        if (a > best && a > id.width * id.height * 0.15) { const ap = new cv.Mat(); cv.approxPolyDP(c, ap, 0.02 * cv.arcLength(c, true), true);
          if (ap.rows === 4 && cv.isContourConvex(ap)) { best = a; q = []; for (let k = 0; k < 4; k++) q.push({x: ap.data32S[k * 2] / id.width, y: ap.data32S[k * 2 + 1] / id.height}); }
          ap.delete(); } c.delete(); }
    } finally { src.delete(); g.delete(); e.delete(); cs.delete(); hi.delete(); }
    return q && order(q);
  }

  /* ---------- flatten + clean ---------- */
  function homography(s, d) {   // 3x3 mapping points d -> s (solve 8x8)
    const A = [], b = [];
    for (let i = 0; i < 4; i++) { const {x, y} = d[i], {x: u, y: v} = s[i];
      A.push([x, y, 1, 0, 0, 0, -u * x, -u * y]); b.push(u); A.push([0, 0, 0, x, y, 1, -v * x, -v * y]); b.push(v); }
    for (let c = 0; c < 8; c++) { let p = c; for (let r = c + 1; r < 8; r++) if (Math.abs(A[r][c]) > Math.abs(A[p][c])) p = r;
      [A[c], A[p]] = [A[p], A[c]]; [b[c], b[p]] = [b[p], b[c]];
      for (let r = 0; r < 8; r++) if (r !== c) { const f = A[r][c] / A[c][c]; for (let k = c; k < 8; k++) A[r][k] -= f * A[c][k]; b[r] -= f * b[c]; } }
    return [...b.map((v, i) => v / A[i][i]), 1];
  }
  function flatten(bmp, q) {   // q in 0..1 of bmp -> grey, straightened page canvas
    const W = bmp.width, Hh = bmp.height, P = q.map(p => ({x: p.x * W, y: p.y * Hh}));
    const dist = (a, c) => Math.hypot(a.x - c.x, a.y - c.y);
    let ow = Math.max(dist(P[0], P[1]), dist(P[3], P[2])), oh = Math.max(dist(P[0], P[3]), dist(P[1], P[2]));
    const z = Math.min(1, 2600 / Math.max(ow, oh)); ow = Math.round(ow * z); oh = Math.round(oh * z);
    const sc = document.createElement("canvas"); sc.width = W; sc.height = Hh; const sx = sc.getContext("2d"); sx.drawImage(bmp, 0, 0);
    const sd = sx.getImageData(0, 0, W, Hh).data, out = document.createElement("canvas"); out.width = ow; out.height = oh;
    const ox = out.getContext("2d"), od = ox.createImageData(ow, oh), m = homography(P, [{x: 0, y: 0}, {x: ow, y: 0}, {x: ow, y: oh}, {x: 0, y: oh}]);
    const Lm = new Uint8Array(ow * oh), hist = new Uint32Array(256);
    for (let y = 0; y < oh; y++) for (let x = 0; x < ow; x++) {
      const w = m[6] * x + m[7] * y + 1, u = ((m[0] * x + m[1] * y + m[2]) / w) | 0, v = ((m[3] * x + m[4] * y + m[5]) / w) | 0;
      let l = 255; if (u >= 0 && v >= 0 && u < W && v < Hh) { const k = (v * W + u) * 4; l = (sd[k] * 77 + sd[k + 1] * 150 + sd[k + 2] * 29) >> 8; }
      Lm[y * ow + x] = l; hist[l]++; }
    let lo = 0, hi = 255, acc = 0; const n = ow * oh;   // paper -> white, ink -> dark
    for (let i = 0; i < 256; i++) { acc += hist[i]; if (acc > n * 0.02) { lo = i; break; } }
    acc = 0; for (let i = 255; i >= 0; i--) { acc += hist[i]; if (acc > n * 0.25) { hi = i; break; } }
    const span = Math.max(30, hi - lo);
    for (let i = 0; i < n; i++) { const v = Math.max(0, Math.min(255, ((Lm[i] - lo) * 255 / span) | 0)); od.data[i * 4] = od.data[i * 4 + 1] = od.data[i * 4 + 2] = v; od.data[i * 4 + 3] = 255; }
    ox.putImageData(od, 0, 0); return out;
  }

  /* ---------- scanner dialog ---------- */
  const d = document.createElement("dialog"); d.id = "scan2"; d.setAttribute("aria-label", "Scan with the camera");
  d.innerHTML = `<div class="s2live"><video playsinline muted autoplay></video><canvas class="s2ov" aria-hidden="true"></canvas>
    <p class="s2coach" role="status" aria-live="polite">Starting the camera…</p>
    <div class="s2btns"><button class="go s2take">&#128248; Take it now</button><button class="go s2pick">&#128444;&#65039; Use a photo I took</button><button class="go s2shut">Close</button></div></div>
    <div class="s2done" hidden><canvas class="s2res" aria-label="The flattened page"></canvas>
    <p class="s2msg" role="status" aria-live="polite">Can you read the words?</p>
    <div class="s2row s2a"><button class="go s2use">&#10003; Use this page</button><button class="go s2fix">&#9998; Fix the corners</button><button class="go s2again">&#8634; Take it again</button></div>
    <div class="s2row s2b" hidden><button class="go s2read">&#10003; Done, read it</button><button class="go s2next">&#128247; Add another page</button></div></div>
    <div class="s2corner" hidden><p>Drag the 4 dots onto the paper's corners.</p><div class="s2cw"><canvas class="s2cc"></canvas></div>
    <div class="s2row"><button class="go s2cok">&#10003; Looks right</button></div></div>
    <input type="file" class="s2file" accept="image/*" hidden>`;
  document.body.append(d);
  const v = d.querySelector("video"), ov = d.querySelector(".s2ov"), ox = ov.getContext("2d"), coach = d.querySelector(".s2coach");
  const small = document.createElement("canvas"), sx = small.getContext("2d", {willReadFrequently: true});
  let stream = null, timer = 0, raf = 0, quad = null, steady = 0, frame = null, shotQ = null, page = null, job = null, pages = 0, busy = false;
  const say = t => { if (coach.textContent !== t) coach.textContent = t; };
  const show = w => { for (const k of ["s2live", "s2done", "s2corner"]) d.querySelector("." + k).hidden = k !== w; };

  function tick() {
    if (!v.videoWidth || busy) return;
    const w = 160, h = Math.round(160 * v.videoHeight / v.videoWidth); small.width = w; small.height = h; sx.drawImage(v, 0, 0, w, h);
    const id = sx.getImageData(0, 0, w, h);
    let q = null; try { if (cvReady) q = cvFind(id); } catch { cvReady = false; }
    q = q || lightFind(id.data, w, h);
    if (!q) { quad = null; steady = 0; say("Put the whole paper in view, on a darker table if you can"); return; }
    const moved = quad ? Math.max(...q.map((p, i) => Math.hypot(p.x - quad[i].x, p.y - quad[i].y))) : 1;
    quad = quad ? q.map((p, i) => ({x: quad[i].x * .5 + p.x * .5, y: quad[i].y * .5 + p.y * .5})) : q;
    steady = moved < 0.02 ? steady + 1 : 0;
    say(steady > 6 ? "Got it, hold still…" : "Hold the phone steady over the paper");
    if (steady > 9) take();
  }
  function draw(t) {   // outline on the page + the wand light sweeping down it
    raf = requestAnimationFrame(draw);
    const r = v.getBoundingClientRect(); if (ov.width !== r.width) { ov.width = r.width; ov.height = r.height; }
    ox.clearRect(0, 0, ov.width, ov.height); if (!quad || !v.videoWidth) return;
    const s = Math.max(r.width / v.videoWidth, r.height / v.videoHeight), dx = (r.width - v.videoWidth * s) / 2, dy = (r.height - v.videoHeight * s) / 2;
    const P = quad.map(p => ({x: dx + p.x * v.videoWidth * s, y: dy + p.y * v.videoHeight * s}));
    const ok = Math.min(1, steady / 9), col = getComputedStyle(document.body).getPropertyValue("--bolt").trim() || "#7c5cbf";
    ox.lineJoin = "round"; ox.shadowColor = col; ox.shadowBlur = 18; ox.strokeStyle = col; ox.lineWidth = 3 + ok * 5;
    ox.beginPath(); P.forEach((p, i) => i ? ox.lineTo(p.x, p.y) : ox.moveTo(p.x, p.y)); ox.closePath(); ox.stroke();
    ox.fillStyle = "rgba(255,255,255,0.08)"; ox.fill();
    if (still.matches) return;
    const k = (t % 1600) / 1600, a = {x: P[0].x + (P[3].x - P[0].x) * k, y: P[0].y + (P[3].y - P[0].y) * k}, b = {x: P[1].x + (P[2].x - P[1].x) * k, y: P[1].y + (P[2].y - P[1].y) * k};
    const g = ox.createLinearGradient(a.x, a.y - 40, a.x, a.y + 4); g.addColorStop(0, "rgba(255,255,255,0)"); g.addColorStop(1, "rgba(255,255,255,0.55)");
    ox.shadowBlur = 24; ox.strokeStyle = "#fff"; ox.lineWidth = 4; ox.beginPath(); ox.moveTo(a.x, a.y); ox.lineTo(b.x, b.y); ox.stroke();
    ox.shadowBlur = 0; ox.fillStyle = g; ox.beginPath(); ox.moveTo(a.x, a.y - 40); ox.lineTo(b.x, b.y - 40); ox.lineTo(b.x, b.y); ox.lineTo(a.x, a.y); ox.fill();
  }
  async function start() {
    d.open || d.showModal(); show("s2live"); steady = 0; quad = null; say("Starting the camera…"); loadCv();
    if (!navigator.mediaDevices?.getUserMedia) return d.querySelector(".s2file").click();
    try {
      stream = stream || await navigator.mediaDevices.getUserMedia({audio: false, video: {facingMode: {ideal: "environment"}, width: {ideal: 3840}, height: {ideal: 2160}}});
      v.srcObject = stream; await v.play();
    } catch { stop(); say("No camera here. Pick a photo instead."); d.querySelector(".s2file").click(); return; }
    clearInterval(timer); timer = setInterval(tick, 120); cancelAnimationFrame(raf); raf = requestAnimationFrame(draw);
  }
  function stop() { clearInterval(timer); cancelAnimationFrame(raf); stream?.getTracks().forEach(t => t.stop()); stream = null; v.srcObject = null; }
  async function take() {
    if (busy) return; busy = true; clearInterval(timer); say("Taking it…");
    try {
      let bmp = null; const tr = stream?.getVideoTracks()[0];
      if (window.ImageCapture && tr) { try { bmp = await createImageBitmap(await new ImageCapture(tr).takePhoto()); } catch {} }
      if (!bmp) { const c = document.createElement("canvas"); c.width = v.videoWidth; c.height = v.videoHeight; c.getContext("2d").drawImage(v, 0, 0); bmp = c; }
      stop(); frame = bmp; shotQ = quad || [{x: .03, y: .03}, {x: .97, y: .03}, {x: .97, y: .97}, {x: .03, y: .97}];
      result();
      if (!quad) fixCorners();
    } finally { busy = false; }
  }
  function result() {
    page = flatten(frame, shotQ); const c = d.querySelector(".s2res"); c.width = page.width; c.height = page.height; c.getContext("2d").drawImage(page, 0, 0);
    show("s2done"); d.querySelector(".s2a").hidden = false; d.querySelector(".s2b").hidden = true;
    d.querySelector(".s2msg").textContent = "Can you read the words?"; d.querySelector(".s2use").focus();
  }
  function fixCorners() {   // drag the 4 dots
    show("s2corner"); const c = d.querySelector(".s2cc"), k = Math.min(1, 900 / Math.max(frame.width, frame.height));
    c.width = Math.round(frame.width * k); c.height = Math.round(frame.height * k); const x = c.getContext("2d"); let drag = -1;
    const paint = () => { x.drawImage(frame, 0, 0, c.width, c.height); x.strokeStyle = "#7c5cbf"; x.lineWidth = 3; x.beginPath();
      shotQ.forEach((p, i) => i ? x.lineTo(p.x * c.width, p.y * c.height) : x.moveTo(p.x * c.width, p.y * c.height)); x.closePath(); x.stroke();
      shotQ.forEach(p => { x.fillStyle = "#fff"; x.beginPath(); x.arc(p.x * c.width, p.y * c.height, 14, 0, 7); x.fill(); x.stroke(); }); };
    const at = e => { const r = c.getBoundingClientRect(); return {x: Math.max(0, Math.min(1, (e.clientX - r.left) / r.width)), y: Math.max(0, Math.min(1, (e.clientY - r.top) / r.height))}; };
    c.onpointerdown = e => { const p = at(e); drag = shotQ.reduce((b, q, i) => Math.hypot(q.x - p.x, q.y - p.y) < Math.hypot(shotQ[b].x - p.x, shotQ[b].y - p.y) ? i : b, 0); c.setPointerCapture(e.pointerId); shotQ[drag] = p; paint(); };
    c.onpointermove = e => { if (drag >= 0) { shotQ[drag] = at(e); paint(); } };
    c.onpointerup = () => { drag = -1; };
    paint();
  }
  async function send(btn) {
    btn.disabled = true; d.querySelector(".s2msg").textContent = "Sending it…";
    const blob = await new Promise(r => page.toBlob(r, "image/jpeg", .88));
    const r = await fetch("/api/cam/page?job=" + (job || "new"), {method: "PUT", headers: H, body: blob}).catch(() => null);
    const j = r ? await r.json().catch(() => ({})) : {}; btn.disabled = false;
    if (!r || !r.ok) { d.querySelector(".s2msg").textContent = j.error || "That did not send. Tap Use this page again."; return; }
    job = j.job; pages = j.page;
    d.querySelector(".s2msg").textContent = `Page ${pages} saved. The words are being read. Another page?`;
    d.querySelector(".s2a").hidden = true; d.querySelector(".s2b").hidden = false; d.querySelector(".s2read").focus();
  }
  async function readIt() {
    await fetch("/api/cam/read", {method: "POST", headers: J, body: JSON.stringify({job})});
    const id = job; stop(); d.close(); job = null; pages = 0; review(id, true);
  }
  d.querySelector(".s2file").onchange = async e => {   // a photo she already took: corners start at the edges
    const f = e.target.files[0]; e.target.value = ""; if (!f) return;
    d.open || d.showModal(); stop(); frame = await createImageBitmap(f);
    const w = 200, h = Math.round(200 * frame.height / frame.width); small.width = w; small.height = h; sx.drawImage(frame, 0, 0, w, h);
    const id = sx.getImageData(0, 0, w, h); let q = null; try { if (cvReady) q = cvFind(id); } catch {}
    shotQ = q || lightFind(id.data, w, h) || [{x: .02, y: .02}, {x: .98, y: .02}, {x: .98, y: .98}, {x: .02, y: .98}];
    result();
  };
  d.addEventListener("click", e => {
    const t = e.target.closest("button"); if (!t) return;
    if (t.classList.contains("s2take")) take();
    else if (t.classList.contains("s2pick")) d.querySelector(".s2file").click();
    else if (t.classList.contains("s2shut")) { stop(); d.close(); }
    else if (t.classList.contains("s2again") || t.classList.contains("s2next")) start();
    else if (t.classList.contains("s2fix")) fixCorners();
    else if (t.classList.contains("s2cok")) result();
    else if (t.classList.contains("s2use")) send(t);
    else if (t.classList.contains("s2read")) readIt();
  });
  d.addEventListener("close", stop);
  const chip = $("#camchip"); if (chip) chip.onclick = () => { job = null; pages = 0; start(); };

  /* ---------- review sheet ---------- */
  const R = document.createElement("dialog"); R.id = "review"; R.setAttribute("aria-label", "Check it before you save");
  R.innerHTML = `<div class="rvwrap"><div class="rvhead"><h2>Check it before you save</h2><p class="rvstat" role="status" aria-live="polite"></p></div>
    <div class="rvbody"><form class="rvform" autocomplete="off">
      <div class="rvpics"></div>
      <label>Title <input name="title"></label>
      <label>Second line <input name="subtitle"></label>
      <label>Most important thing <input name="callout"></label>
      <fieldset class="rvfacts"><legend>Key facts</legend><div class="rows"></div><button type="button" class="link addfact">+ Add a line</button></fieldset>
      <label>To do (one per line) <textarea name="todo" rows="3"></textarea></label>
      <label>Total <input name="total"></label>
      <fieldset class="rvsecs"><legend>Parts of the page</legend><div class="rows"></div><button type="button" class="link addsec">+ Add a part</button></fieldset>
      <details class="rvwords"><summary>Words read from the page</summary><pre></pre></details>
    </form>
    <div class="rvprev"><p class="rvplabel">How it will look</p><div class="rvframe"><iframe sandbox="" title="Page preview"></iframe></div></div></div>
    <div class="rvbar"><div class="cnt" role="group" aria-label="Copies"><button type="button" class="go less" aria-label="One less copy">&minus;</button>
      <input class="copies" type="number" min="1" max="20" value="1" aria-label="How many copies"><button type="button" class="go more" aria-label="One more copy">+</button></div>
      <button type="button" class="go rvsave">&#128190; Save</button><button type="button" class="go rvprint">&#128424; Save and print</button>
      <button type="button" class="link rvquit">Start over</button></div></div>`;
  document.body.append(R);
  const F = R.querySelector(".rvform"), stat = R.querySelector(".rvstat"), frm = R.querySelector("iframe");
  new ResizeObserver(([e]) => { frm.style.transform = `scale(${e.contentRect.width / 816})`; }).observe(R.querySelector(".rvframe"));
  let RJ = null, poll = 0, touched = new Set(), D = null, prevT = 0, done = false;
  const factRow = (f = {}) => `<div class="frow"><input class="fl" aria-label="What" placeholder="What" value="${esc(f.label)}"><input class="fv" aria-label="Value" placeholder="Value" value="${esc(f.value)}"><button type="button" class="link xrow" aria-label="Remove this line">&times;</button></div>`;
  const secRow = (s = {}) => `<div class="srow"><input class="sh" aria-label="Heading" placeholder="Heading" value="${esc(s.heading)}"><textarea class="st" rows="3" aria-label="Text">${esc(s.text)}</textarea><button type="button" class="link xrow" aria-label="Remove this part">&times;</button></div>`;
  function partial(s) {   // the AI's JSON so far -> an object (close open strings/brackets)
    const i = s.indexOf("{"); if (i < 0) return null; s = s.slice(i);
    const st = []; let inS = false, es = false;
    for (const ch of s) { if (inS) { if (es) es = false; else if (ch === "\\") es = true; else if (ch === '"') inS = false; continue; }
      if (ch === '"') inS = true; else if (ch === "{" || ch === "[") st.push(ch); else if (ch === "}" || ch === "]") st.pop(); }
    let t = s + (inS ? '"' : "");
    for (let k = 0; k < 3; k++) t = t.replace(/,\s*$/, "").replace(/"[^"]*"\s*:\s*$/, "").replace(/:\s*$/, "").replace(/,\s*"[^"]*"$/, "");
    t += st.reverse().map(c => c === "{" ? "}" : "]").join("");
    try { return JSON.parse(t); } catch { return null; }
  }
  function normFacts(f) { if (!f) return []; if (!Array.isArray(f)) f = Object.entries(f).map(([label, value]) => ({label, value}));
    return f.filter(x => x && typeof x === "object").map(x => ({label: x.label ?? "", value: x.value ?? ""})); }
  function fill(o, final) {
    if (!o) return;
    for (const k of ["title", "subtitle", "callout", "total"]) if (!touched.has(k) && o[k] != null && typeof o[k] !== "object") { const el = F.elements[k]; if (el.value !== String(o[k])) { el.value = o[k]; el.classList.add("filled"); } }
    if (!touched.has("todo") && Array.isArray(o.todo)) F.elements.todo.value = o.todo.filter(x => typeof x === "string").join("\n");
    if (!touched.has("facts") && o.facts) { const fs = normFacts(o.facts); const box = R.querySelector(".rvfacts .rows"); if (box.children.length !== fs.length || final) box.innerHTML = fs.map(factRow).join("");
      else fs.forEach((f, i) => { const r = box.children[i]; r.querySelector(".fl").value = f.label; r.querySelector(".fv").value = f.value; }); }
    if (!touched.has("sections") && Array.isArray(o.sections)) { const ss = o.sections.filter(x => x && typeof x === "object"); const box = R.querySelector(".rvsecs .rows");
      if (box.children.length !== ss.length || final) box.innerHTML = ss.map(secRow).join("");
      else ss.forEach((s, i) => { const r = box.children[i]; r.querySelector(".sh").value = s.heading ?? ""; r.querySelector(".st").value = s.text ?? ""; }); }
    D = {...(D || {}), kind: o.kind || (D && D.kind) || "other", table: o.table || (D && D.table) || null};
    preview();
  }
  function fields() {
    return {kind: (D && D.kind) || "other", table: (D && D.table) || null, title: F.elements.title.value, subtitle: F.elements.subtitle.value,
      callout: F.elements.callout.value, total: F.elements.total.value, todo: F.elements.todo.value.split("\n").map(s => s.trim()).filter(Boolean),
      facts: [...R.querySelectorAll(".frow")].map(r => ({label: r.querySelector(".fl").value, value: r.querySelector(".fv").value})).filter(f => f.value.trim()),
      sections: [...R.querySelectorAll(".srow")].map(r => ({heading: r.querySelector(".sh").value, text: r.querySelector(".st").value})).filter(s => s.text.trim())};
  }
  function preview() {
    clearTimeout(prevT);
    prevT = setTimeout(async () => {
      const r = await fetch("/api/cam/preview", {method: "POST", headers: J, body: JSON.stringify({d: fields(), action: RJ?.action || "nicer", camera: RJ?.camera})}).catch(() => null);
      if (r && r.ok) frm.srcdoc = await r.text();
    }, 450);
  }
  async function tickR(id) {
    const r = await fetch("/api/cam/" + id, {headers: H}).catch(() => null); if (!r || !r.ok) { stat.textContent = "That scan is gone. Start a new one."; return; }
    const j = await r.json(); RJ = {...j, id};
    if (j.camera && !R.querySelector(".rvpics img")) R.querySelector(".rvpics").innerHTML = j.pages.map(p => `<img src="/api/cam/${id}/p${p.n}.jpg" alt="Page ${p.n} as scanned">`).join("");
    R.querySelector(".rvwords pre").textContent = j.text || "";
    if (j.text) R.querySelector(".rvwords").hidden = false;
    if (j.stage === "done" && j.d) {
      fill(j.d, true); done = true; F.classList.remove("busy"); R.querySelectorAll(".rvbar .go").forEach(b => b.disabled = false);
      stat.textContent = j.msg || "Done. Fix anything you like, then Save."; return;
    }
    const pend = j.pages.filter(p => !p.done).length;
    stat.textContent = pend ? `Reading the words… (${j.pages.length - pend} of ${j.pages.length} pages)` : (j.raw ? "Filling in the blanks…" : "Reading it…");
    if (j.raw) fill(partial(j.raw), false);
    poll = setTimeout(() => tickR(id), 700);
  }
  function review(id, camera) {
    clearTimeout(poll); touched = new Set(); D = null; done = false; F.reset();
    R.querySelector(".rvfacts .rows").innerHTML = ""; R.querySelector(".rvsecs .rows").innerHTML = ""; R.querySelector(".rvpics").innerHTML = "";
    R.querySelector(".rvwords").hidden = true; R.querySelector(".copies").value = 1; frm.srcdoc = "";
    R.querySelectorAll(".rvbar .go.rvsave,.rvbar .go.rvprint").forEach(b => b.disabled = true); F.classList.add("busy");
    stat.textContent = camera ? "Reading the words…" : "Reading it…"; R.showModal(); tickR(id);
  }
  F.addEventListener("input", e => {
    const t = e.target; t.classList.remove("filled");
    touched.add(t.closest(".rvfacts") ? "facts" : t.closest(".rvsecs") ? "sections" : t.name); preview();
  });
  R.addEventListener("click", async e => {
    const t = e.target.closest("button"); if (!t) return;
    if (t.classList.contains("addfact")) { touched.add("facts"); R.querySelector(".rvfacts .rows").insertAdjacentHTML("beforeend", factRow()); R.querySelector(".rvfacts .frow:last-child .fl").focus(); }
    else if (t.classList.contains("addsec")) { touched.add("sections"); R.querySelector(".rvsecs .rows").insertAdjacentHTML("beforeend", secRow()); R.querySelector(".rvsecs .srow:last-child .sh").focus(); }
    else if (t.classList.contains("xrow")) { touched.add(t.closest(".rvfacts") ? "facts" : "sections"); t.parentElement.remove(); preview(); }
    else if (t.classList.contains("less") || t.classList.contains("more")) { const c = R.querySelector(".copies"); c.value = Math.max(1, Math.min(20, (+c.value || 1) + (t.classList.contains("more") ? 1 : -1))); }
    else if (t.classList.contains("rvquit")) { if (confirm("Throw this away and start over? Nothing was saved.")) { clearTimeout(poll); R.close(); } }
    else if (t.classList.contains("rvsave") || t.classList.contains("rvprint")) {
      const pr = t.classList.contains("rvprint"); R.querySelectorAll(".rvbar .go").forEach(b => b.disabled = true); stat.textContent = "Saving…";
      const r = await fetch("/api/cam/save", {method: "POST", headers: J, body: JSON.stringify({job: RJ.id, d: fields(), action: RJ.action, print: pr, copies: R.querySelector(".copies").value})}).catch(() => null);
      const j = r ? await r.json().catch(() => ({})) : {};
      R.querySelectorAll(".rvbar .go").forEach(b => b.disabled = false);
      if (!r || !r.ok) { stat.textContent = j.error || "That did not save. Try again."; return; }
      R.close(); toast(pr ? (j.printed ? "Saved and sent to the printer" : "Saved. The printer didn't take it; check the alerts.") : "Saved to your papers. It's at the top of the list.");
      try { window.state?.(); } catch {}
    }
  });
  R.addEventListener("close", () => clearTimeout(poll));
  window.pdReview = {
    async fromItem(id, action, kind) {
      const r = await fetch("/api/read", {method: "POST", headers: J, body: JSON.stringify({id, action, kind})}).catch(() => null);
      const j = r ? await r.json().catch(() => ({})) : {};
      if (!r || !r.ok) return toast(j.error || "That did not work");
      review(j.job, false);
    }
  };
})();
