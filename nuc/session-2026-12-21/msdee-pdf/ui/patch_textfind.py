"""TEXTFIND-12-21 (Jason: white paper on a white table): when no paper edge is found (or the "paper" is the whole
view), find the block of words instead (dense small edges), pad it, and auto-take once it and the picture hold
still (frame-to-frame change small)."""
p = "/home/user/print-dammit/static/cam.js"; s = open(p, encoding="utf-8").read()
R = [
 ("  function tick() {",
  "  let prevG = null;\n"
  "  function textFind(img, w, h) {   // TEXTFIND-12-21: box around the words when the paper edge can't be seen\n"
  "    const T = 8, cw = Math.floor(w / T), ch = Math.floor(h / T), cnt = new Uint16Array(cw * ch), G = new Uint8Array(w * h);\n"
  "    for (let i = 0; i < w * h; i++) G[i] = (img[i * 4] * 77 + img[i * 4 + 1] * 150 + img[i * 4 + 2] * 29) >> 8;\n"
  "    for (let y = 1; y < h - 1; y++) for (let x = 1; x < w - 1; x++) { const i = y * w + x;\n"
  "      if (Math.abs(G[i + 1] - G[i - 1]) + Math.abs(G[i + w] - G[i - w]) > 60) { const cx = Math.floor(x / T), cy = Math.floor(y / T); if (cx < cw && cy < ch) cnt[cy * cw + cx]++; } }\n"
  "    const xs = [], ys = []; for (let cy = 0; cy < ch; cy++) for (let cx = 0; cx < cw; cx++) if (cnt[cy * cw + cx] >= 6) { xs.push(cx); ys.push(cy); }\n"
  "    if (xs.length < 6) return null;\n"
  "    xs.sort((a, b) => a - b); ys.sort((a, b) => a - b); const k = Math.floor(xs.length * .03);\n"
  "    let x0 = xs[k] / cw, x1 = (xs[xs.length - 1 - k] + 1) / cw, y0 = ys[k] / ch, y1 = (ys[ys.length - 1 - k] + 1) / ch;\n"
  "    if ((x1 - x0) * (y1 - y0) < 0.08) return null;\n"
  "    const px = .05, py = .05; x0 = Math.max(0, x0 - px); y0 = Math.max(0, y0 - py); x1 = Math.min(1, x1 + px); y1 = Math.min(1, y1 + py);\n"
  "    const q = [{x: x0, y: y0}, {x: x1, y: y0}, {x: x1, y: y1}, {x: x0, y: y1}]; q.text = true; q.G = G; return q;\n"
  "  }\n"
  "  const area = q => { let a = 0; for (let i = 0; i < 4; i++) { const p = q[i], n = q[(i + 1) % 4]; a += p.x * n.y - n.x * p.y; } return Math.abs(a) / 2; };\n"
  "  function tick() {"),
 ("    q = q || lightFind(id.data, w, h);\n"
  "    if (!q) { quad = null; steady = 0; say(\"Put the whole paper in view, on a darker table if you can\"); return; }\n",
  "    q = q || lightFind(id.data, w, h);\n"
  "    if (q && area(q) > 0.9) q = null;   // TEXTFIND-12-21: 'paper' = whole view means white on white\n"
  "    q = q || textFind(id.data, w, h);\n"
  "    if (!q) { quad = null; steady = 0; prevG = null; say(\"Put the whole paper in view\"); return; }\n"
  "    if (q.text) {   // still picture? compare with the last frame\n"
  "      let diff = 0; if (prevG && prevG.length === q.G.length) { for (let i = 0; i < q.G.length; i += 3) diff += Math.abs(q.G[i] - prevG[i]); diff /= q.G.length / 3; } else diff = 99;\n"
  "      prevG = q.G; if (diff > 6) { quad = q; steady = 0; say(\"Found the words. Hold the phone still…\"); return; }\n"
  "    }\n"),
 ('    say(steady > 6 ? "Got it, hold still…" : "Hold the phone steady over the paper");',
  '    say(steady > 6 ? "Got it, hold still…" : q.text ? "Found the words. Hold the phone still…" : "Hold the phone steady over the paper");'),
]
for a, b in R:
    assert s.count(a) == 1, a[:70]; s = s.replace(a, b)
open(p, "w", encoding="utf-8").write(s); print("ok")
