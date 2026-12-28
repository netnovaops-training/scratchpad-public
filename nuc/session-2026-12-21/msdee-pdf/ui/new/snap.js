/* Guided photo of a paper (12-21 AFK, ticket P2-UI-print-dammit-guided-phone-camera-scan; Jason: "coach her to line
   the picture up so it's flat and straight ... fills the frame ... as if it were a digital scan").
   Live camera with a paper-shaped box and ONE big line of coaching at a time:
     1. phone flat over the paper (or straight up for a paper on a wall)   - DeviceOrientation, within 10 degrees
     2. paper fills the box (brighter inside the box than around it)       - a 64 px wide sample of the video
     3. hold still about a second                                          - frame-to-frame difference
   then it takes the photo by itself (a big "Take it now" button always works). The photo is cropped to the box and
   uploaded like the old camera button (PUT /api/upload, then /api/nicer reads it on the PC). Several parts of one big
   flyer = several photos. No camera (or permission said no) = the old phone camera picker. */
(() => {
  const $ = s => document.querySelector(s), chip = $("#camchip"), H = {"X-Requested-With": "printdammit"};
  if (!chip || !navigator.mediaDevices?.getUserMedia) return;   // old camera picker stays
  const d = document.createElement("dialog"); d.id = "snap"; d.setAttribute("aria-label", "Photo of a paper");
  d.innerHTML = `<div class="snapwrap"><video playsinline muted autoplay></video><div class="sframe" aria-hidden="true"></div>
    <p class="coach" role="status" aria-live="polite">Starting the camera…</p>
    <div class="snapbtns"><button class="go take">&#128248; Take it now</button><button class="go shut">Close</button></div></div>
    <div class="snapdone" hidden><img alt="The photo you just took"><p class="sdmsg" role="status" aria-live="polite">Can you read the words?</p>
    <div class="row one"><button class="go use">&#10003; Use this photo</button><button class="go again">&#8634; Take it again</button></div>
    <div class="row two" hidden><button class="go next">&#128247; Take the next part of this paper</button><button class="go shut">&#10003; That's all</button></div></div>`;
  document.body.append(d);
  const v = d.querySelector("video"), fr = d.querySelector(".sframe"), coach = d.querySelector(".coach"),
        done = d.querySelector(".snapdone"), img = d.querySelector("img"), msg = d.querySelector(".sdmsg");
  let stream = null, timer = 0, tilt = null, prev = null, still = 0, shot = null, part = 1, since = 0, busy = false;
  const sc = document.createElement("canvas"), sx = sc.getContext("2d", {willReadFrequently: true});
  addEventListener("deviceorientation", e => { if (e.beta != null) tilt = {b: e.beta, g: e.gamma}; });
  const say = t => { if (coach.textContent !== t) coach.textContent = t; };

  function box() {   // the paper box in video pixels (the video is shown "cover", so undo that scaling)
    const w = v.getBoundingClientRect(), f = fr.getBoundingClientRect(), s = Math.max(w.width / v.videoWidth, w.height / v.videoHeight);
    const ox = (w.width - v.videoWidth * s) / 2, oy = (w.height - v.videoHeight * s) / 2;
    return {x: (f.left - w.left - ox) / s, y: (f.top - w.top - oy) / s, w: f.width / s, h: f.height / s};
  }
  function level() {
    if (!tilt) return true;   // no tilt sensor: skip this step
    const flat = Math.abs(tilt.b) < 10 && Math.abs(tilt.g) < 10, up = Math.abs(Math.abs(tilt.b) - 90) < 10 && Math.abs(tilt.g) < 10;
    return flat || up;
  }
  function look() {   // returns {fill: "ok"|"closer"|"back", moved}
    const W = 64, Hh = Math.round(64 * v.videoHeight / v.videoWidth), k = W / v.videoWidth;
    sc.width = W; sc.height = Hh; sx.drawImage(v, 0, 0, W, Hh);
    const px = sx.getImageData(0, 0, W, Hh).data, b = box(), L = new Float32Array(W * Hh);
    for (let i = 0; i < W * Hh; i++) L[i] = px[i * 4] * .3 + px[i * 4 + 1] * .59 + px[i * 4 + 2] * .11;
    const x0 = b.x * k, y0 = b.y * k, x1 = (b.x + b.w) * k, y1 = (b.y + b.h) * k, m = 4;
    let si = 0, ni = 0, so = 0, no = 0;
    for (let y = 0; y < Hh; y++) for (let x = 0; x < W; x++) {
      const inBox = x >= x0 && x < x1 && y >= y0 && y < y1, ring = !inBox && x >= x0 - m && x < x1 + m && y >= y0 - m && y < y1 + m;
      if (inBox) { si += L[y * W + x]; ni++; } else if (ring) { so += L[y * W + x]; no++; }
    }
    const li = si / (ni || 1), lo = so / (no || 1);
    let bright = 0;
    for (let y = Math.ceil(y0); y < y1; y++) for (let x = Math.ceil(x0); x < x1; x++) if (L[y * W + x] > lo + 12) bright++;
    const frac = bright / (ni || 1);
    let moved = 99;
    if (prev && prev.length === L.length) { let t = 0; for (let i = 0; i < L.length; i++) t += Math.abs(L[i] - prev[i]); moved = t / L.length; }
    prev = L;
    const fill = li - lo > 15 && frac > .75 ? "ok" : (li - lo < 8 && li > 140 ? "back" : "closer");
    return {fill, moved};
  }
  function tick() {
    if (!v.videoWidth || busy) return;
    const r = look(), lv = level(), fillOk = r.fill === "ok" || Date.now() - since > 9000;   // white table: give up on step 2
    let ok = false;
    if (!lv) say("Hold the phone flat over the paper");
    else if (!fillOk) say(r.fill === "back" ? "Move the phone back a little" : "Move closer so the paper fills the box");
    else if (r.moved > 5) { say("Hold still…"); still = 0; }
    else { ok = true; still++; say(still > 6 ? "Taking it…" : "Hold still…"); }
    if (!ok) still = 0;
    fr.classList.toggle("ok", lv && fillOk);
    if (still > 7) take();
  }
  async function start() {
    d.showModal(); done.hidden = true; d.querySelector(".snapwrap").hidden = false; still = 0; prev = null; since = Date.now();
    say("Starting the camera…");
    try {
      stream = stream || await navigator.mediaDevices.getUserMedia({audio: false,
        video: {facingMode: {ideal: "environment"}, width: {ideal: 3840}, height: {ideal: 2160}}});
      v.srcObject = stream; await v.play();
    } catch (e) {
      stop(); d.close(); $("#cam")?.click();   // no camera here (or "Block"): the phone's own camera picker
      return;
    }
    say("Put the paper in the box"); clearInterval(timer); timer = setInterval(tick, 150);
  }
  function stop() { clearInterval(timer); stream?.getTracks().forEach(t => t.stop()); stream = null; v.srcObject = null; }
  async function take() {
    if (busy) return; busy = true; clearInterval(timer); say("Taking it…");
    try {
      const b = box(); let src = v, sw = v.videoWidth, sh = v.videoHeight;
      const tr = stream?.getVideoTracks()[0];
      if (window.ImageCapture && tr) {   // full camera resolution when the phone allows it
        try { src = await createImageBitmap(await new ImageCapture(tr).takePhoto()); sw = src.width; sh = src.height; } catch { src = v; sw = v.videoWidth; sh = v.videoHeight; }
      }
      const k = sw / v.videoWidth, pad = .03;
      let x = (b.x - b.w * pad) * k, y = (b.y - b.h * pad) * k, w = b.w * (1 + 2 * pad) * k, h = b.h * (1 + 2 * pad) * k;
      x = Math.max(0, x); y = Math.max(0, y); w = Math.min(w, sw - x); h = Math.min(h, sh - y);
      const z = Math.min(1, 2600 / Math.max(w, h)), c = document.createElement("canvas");
      c.width = Math.round(w * z); c.height = Math.round(h * z);
      c.getContext("2d").drawImage(src, x, y, w, h, 0, 0, c.width, c.height);
      shot = await new Promise(r => c.toBlob(r, "image/jpeg", .9));
      img.src = URL.createObjectURL(shot);
      d.querySelector(".snapwrap").hidden = true; done.hidden = false;
      d.querySelector(".one").hidden = false; d.querySelector(".two").hidden = true; msg.textContent = "Can you read the words?";
      d.querySelector(".use").focus();
    } finally { busy = false; }
  }
  async function use(btn) {
    btn.disabled = true; msg.textContent = "Sending it…";
    const day = new Date().toLocaleDateString([], {month: "short", day: "numeric"});
    const r = await fetch("/api/upload", {method: "PUT", headers: {...H, "X-Filename": encodeURIComponent(`Paper photo ${day} part ${part}.jpg`)}, body: shot}).catch(() => null);
    const j = r ? await r.json().catch(() => ({})) : {};
    btn.disabled = false;
    if (!r || !r.ok) { msg.textContent = j.error || "That did not send. Tap Use this photo again."; return; }
    fetch("/api/nicer", {method: "POST", headers: {...H, "Content-Type": "application/json"}, body: JSON.stringify({id: j.id, kind: "auto"})}).catch(() => {});
    part++; msg.textContent = "Got it. It is in your list below, and the words are being read.";
    d.querySelector(".one").hidden = true; d.querySelector(".two").hidden = false; d.querySelector(".next").focus();
    window.state?.();
  }
  d.addEventListener("click", e => {
    const t = e.target.closest("button"); if (!t) return;
    if (t.classList.contains("take")) take();
    else if (t.classList.contains("shut")) { stop(); d.close(); part = 1; try { window.state?.(); } catch {} }
    else if (t.classList.contains("again") || t.classList.contains("next")) start();
    else if (t.classList.contains("use")) use(t);
  });
  d.addEventListener("close", stop);
  chip.onclick = () => { part = 1; start(); };
})();
