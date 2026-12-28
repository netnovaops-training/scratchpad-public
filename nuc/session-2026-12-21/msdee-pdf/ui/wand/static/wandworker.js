/* WAND-12-21: the wand scan's number cruncher (a Web Worker, so the camera view never stutters).
   Per camera frame (the page sends one ImageBitmap, ~10 a second, and drops frames while this is busy):
     640 px grey copy -> sharpness (focus) -> paper edges (top/left/right/bottom lines, corners) -> ORB features ->
     match to the last caught piece (else the last frame, else older pieces) -> RANSAC homography = where this view
     sits on the page so far. When the view covers the next box, is sharp (focus settled) and steady, the frame is
     kept as a piece ("caught"). Corner boxes must see their corner, side boxes their side (paper edges place the
     page; Jason 12-21), and a blank corner box with no words is placed by its corner + edges.
   At the end: the 4 paper edges (fitted from every piece) give the page; each full-resolution piece is warped
   straight onto a 1700x2200 Letter page (one resample), light-matched to the page so far, and feather-blended
   (weight = distance from the piece's edge x sharpness), so seams fade out instead of showing a line.
   Without all 4 edges ("Use what I have"), the blended picture of everything seen is returned with a best-guess
   paper outline, and the normal one-picture flow (drag corners) takes over.
   Also runs inline on the page (?wandinline=1) so the speed test can use Chrome's CPU throttle, which does not
   reach workers. */
(function () {
  const isWorker = typeof WorkerGlobalScope !== "undefined" && self instanceof WorkerGlobalScope;
  if (isWorker) importScripts("/opencv.js?v=4100", "/wandgrid.js" + self.location.search);
  const G = self.WandGrid, MW = 640, MIN = 25;
  let cv = null, orb = null, bf = null, none = null, out = null;
  let kind = "letter", K = null, B = [], pieces = [], prev = null, acc = null, ML = {}, debug = false;
  let lastC = null, lastCorners = null, sh = [], lostN = 0, oc = null, ox = null, wmCache = null, gen = 0, focusTop = 0;

  const send = (m, tr) => (out ? out(m) : postMessage(m, tr || []));
  async function init() {
    while (!self.cv || !self.cv.Mat) await new Promise(r => setTimeout(r, 25));
    cv = self.cv;
    orb = new cv.ORB(500); orb.setNLevels?.(4); orb.setFastThreshold?.(40);   // 360x640 grey: ~7 ms on a PC
    bf = new cv.BFMatcher(cv.NORM_HAMMING, false); none = new cv.Mat();
    send({t: "ready"});
  }
  function reset(k, dbg) {
    for (const p of pieces) { p.f.des.delete(); p.g.delete(); p.bmp.close?.(); }
    drop();
    kind = k === "card" ? "card" : "letter"; K = G.KINDS[kind]; B = G.boxes(kind).map(b => ({...b, done: false}));
    pieces = []; prev = null; acc = {top: [], left: [], right: [], bottom: []}; ML = {}; debug = !!dbg;
    lastC = null; lastCorners = null; sh = []; lostN = 0; gen++; focusTop = 0;
  }

  /* ---------- per-frame measurements ---------- */
  async function grey(bmp) {   // 640 px long side; the GPU shrinks it first (much cheaper than reading 1920 px back)
    const k = MW / Math.max(bmp.width, bmp.height), w = Math.round(bmp.width * k), h = Math.round(bmp.height * k);
    if (!oc || oc.width !== w || oc.height !== h) { oc = new OffscreenCanvas(w, h); ox = oc.getContext("2d", {willReadFrequently: true}); }
    const sm = await createImageBitmap(bmp, {resizeWidth: w, resizeHeight: h, resizeQuality: "medium"});
    ox.drawImage(sm, 0, 0); sm.close(); const d = ox.getImageData(0, 0, w, h).data, g = new cv.Mat(h, w, cv.CV_8UC1), o = g.data;
    for (let i = 0, j = 0; j < o.length; i += 4, j++) o[j] = (d[i] * 77 + d[i + 1] * 150 + d[i + 2] * 29) >> 8;
    return g;
  }
  function sharpness(o, w, h) {   // 99.5th percentile of the local contrast step: blur flattens every edge
    const hist = new Uint32Array(511); let n = 0;
    for (let y = 2; y < h - 2; y += 2) for (let x = 2, i = y * w + 2; x < w - 2; x++, i++) { hist[Math.abs(o[i + 1] - o[i - 1]) + Math.abs(o[i + w] - o[i - w])]++; n++; }
    let k = n * 0.005, v = 510; for (; v > 0; v--) { k -= hist[v]; if (k <= 0) break; } return v;
  }
  function edges(o, w, h) {   // paper (bright) vs table: first run of paper from each side -> 4 robust lines
    const hist = new Uint32Array(256); let n = 0; for (let i = 0; i < o.length; i += 5) { hist[o[i]]++; n++; }
    let sum = 0, sb = 0, wb = 0, best = 0, th = 128; for (let i = 0; i < 256; i++) sum += i * hist[i];
    for (let t = 0; t < 256; t++) { wb += hist[t]; if (!wb) continue; const wf = n - wb; if (!wf) break; sb += t * hist[t];
      const mb = sb / wb, mf = (sum - sb) / wf, v = wb * wf * (mb - mf) ** 2; if (v > best) { best = v; th = t; } }
    const RUN = 6, M = 3, P = {top: [], bottom: [], left: [], right: []};
    const scan = (start, step, len, put) => { let run = 0;
      for (let k = 0; k < len; k++) { if (o[start + k * step] > th) { if (++run >= RUN) { const k0 = k - RUN + 1;
        if (k0 > M && k0 < len - 10) { const a = o[start + (k0 - 1) * step], b = o[start + k0 * step]; put(k0 - 1 + (b > a ? Math.min(1, Math.max(0, (th - a) / (b - a))) : 0.5)); } return; } } else run = 0; } };
    for (let x = 4; x < w - 4; x += 3) { scan(x, w, h, y => P.top.push({x, y})); scan((h - 1) * w + x, -w, h, k => P.bottom.push({x, y: h - 1 - k})); }
    for (let y = 4; y < h - 4; y += 3) { scan(y * w, 1, w, x => P.left.push({x, y})); scan(y * w + w - 1, -1, w, k => P.right.push({x: w - 1 - k, y})); }
    const L = {}, span = {top: w, bottom: w, left: h, right: h};
    for (const s in P) {
      const l = G.robustLine(P[s], 1.2, 20); if (!l) continue;
      const flat = s === "top" || s === "bottom"; if (flat ? Math.abs(l.b) < 0.9 : Math.abs(l.a) < 0.9) continue;
      const inl = P[s].filter(p => G.dist(l, p) < 1.2), ex = inl.map(p => flat ? p.x : p.y);
      if (Math.max(...ex) - Math.min(...ex) < span[s] * 0.2) continue;
      l.pts = inl; L[s] = l;
    }
    const C = {}, m = 0.02;
    for (const [c, a, b] of [["tl", "top", "left"], ["tr", "top", "right"], ["bl", "bottom", "left"], ["br", "bottom", "right"]]) {
      if (!L[a] || !L[b]) continue; const p = G.meet(L[a], L[b]);
      if (p && p.x > w * m && p.x < w * (1 - m) && p.y > h * m && p.y < h * (1 - m)) C[c] = p;
    }
    return {L, C, th};
  }
  function corners(g) {   // corners to follow into the next frame: found at half size (4x cheaper), used at full size
    const half = new cv.Mat(), p = new cv.Mat(); cv.pyrDown(g, half); cv.goodFeaturesToTrack(half, p, 90, 0.01, 5, none, 3); half.delete();
    for (let i = 0; i < p.data32F.length; i++) p.data32F[i] = p.data32F[i] * 2 + 0.5;
    return p;
  }
  function feats(g) {
    const kp = new cv.KeyPointVector(), des = new cv.Mat(); orb.detectAndCompute(g, none, kp, des);
    const n = kp.size(), pts = new Float32Array(n * 2);
    for (let i = 0; i < n; i++) { const p = kp.get(i).pt; pts[2 * i] = p.x; pts[2 * i + 1] = p.y; }
    kp.delete(); return {pts, des, n};
  }
  function pairs(a, b, Hb, src, dst) {   // ratio-test matches a -> b; b's points mapped with Hb (to the page so far)
    if (a.n < 12 || b.n < 12) return;
    const mv = new cv.DMatchVectorVector(); bf.knnMatch(a.des, b.des, mv, 2);
    for (let i = 0; i < mv.size(); i++) { const m = mv.get(i);
      if (m.size() > 1) { const p = m.get(0), q = m.get(1);
        if (p.distance < 0.75 * q.distance) { const t = G.ap(Hb, b.pts[2 * p.trainIdx], b.pts[2 * p.trainIdx + 1]);
          src.push(a.pts[2 * p.queryIdx], a.pts[2 * p.queryIdx + 1]); dst.push(t.x, t.y); } }
      m.delete(); }
    mv.delete();
  }
  function solve(src, dst) {
    const n = src.length / 2; if (n < MIN) return null;
    const s = cv.matFromArray(n, 1, cv.CV_32FC2, src), d = cv.matFromArray(n, 1, cv.CV_32FC2, dst), mask = new cv.Mat();
    const Hm = cv.findHomography(s, d, cv.RANSAC, 3, mask); let inl = 0;
    for (let i = 0; i < n; i++) if (mask.data[i]) inl++;
    const H = Hm.rows === 3 ? Array.from(Hm.data64F) : null; s.delete(); d.delete(); mask.delete(); Hm.delete();
    if (!H || inl < MIN) return null;
    const det = H[0] * H[4] - H[1] * H[3];   // sane: no mirror, no wild zoom, little extra tilt
    return det > 0.4 && det < 2.5 && Math.abs(H[6]) < 0.003 && Math.abs(H[7]) < 0.003 ? {H, inl} : null;
  }
  const I3 = [1, 0, 0, 0, 1, 0, 0, 0, 1];
  const drop = () => { if (prev) { prev.pts.delete(); if (!prev.kept) prev.g.delete(); } prev = null; };
  function track(g) {   // every frame: follow the last frame's corners (Lucas-Kanade), guess the motion from the last step
    const V = prev.H0 ? G.mul(G.inv(prev.H), prev.H0) : I3, a = [], b = [];   // prev -> this frame, constant speed
    let T = V; for (let k = 0; k < Math.min(2, prev.miss || 0); k++) T = G.mul(V, T);   // missed frames: further along
    flow(prev.g, g, T, a, b, 0, 4, prev.pts); const src = [], dst = [];
    for (let i = 0; i < a.length; i += 2) { const q = G.ap(prev.H, a[i], a[i + 1]); src.push(b[i], b[i + 1]); dst.push(q.x, q.y); }
    const r = solve(src, dst); return r && {...r, how: "track"};
  }
  function relocate(f) {   // lost: look for this view in the pieces (ORB features), newest first
    for (let i = pieces.length - 1; i >= Math.max(0, pieces.length - 4); i--) {
      const src = [], dst = []; pairs(f, pieces[i].f, pieces[i].H, src, dst); const r = solve(src, dst); if (r) return {...r, how: "found"};
    }
    return null;
  }
  const TC = () => new cv.TermCriteria(cv.TermCriteria_COUNT + cv.TermCriteria_EPS, 30, 0.01);
  function flow(ga, gb, T, src, dst, keep = 200, lv = 2, given = null) {   // corners of a where b also sees (T: a -> b), followed into b (Lucas-Kanade)
    let pa = given;
    if (!pa) {
      const w = gb.cols, h = gb.rows, Ti = G.inv(T), poly = [[6, 6], [w - 6, 6], [w - 6, h - 6], [6, h - 6]].map(([x, y]) => G.ap(Ti, x, y));
      const mask = cv.Mat.zeros(ga.rows, ga.cols, cv.CV_8UC1), pm = cv.matFromArray(4, 1, cv.CV_32SC2, poly.flatMap(p => [Math.round(p.x), Math.round(p.y)]));
      cv.fillConvexPoly(mask, pm, new cv.Scalar(255)); pa = new cv.Mat();
      cv.goodFeaturesToTrack(ga, pa, keep, 0.01, 7, mask, 5); mask.delete(); pm.delete();
    }
    const n = pa.rows; if (n < 12) { if (!given) pa.delete(); return; }
    const pb = new cv.Mat(n, 1, cv.CV_32FC2), st = new cv.Mat(), er = new cv.Mat();
    for (let i = 0; i < n; i++) { const q = G.ap(T, pa.data32F[2 * i], pa.data32F[2 * i + 1]); pb.data32F[2 * i] = q.x; pb.data32F[2 * i + 1] = q.y; }
    const pred = Float32Array.from(pb.data32F);
    cv.calcOpticalFlowPyrLK(ga, gb, pa, pb, st, er, new cv.Size(lv > 2 ? 15 : 21, lv > 2 ? 15 : 21), lv, TC(), cv.OPTFLOW_USE_INITIAL_FLOW);
    for (let i = 0; i < n; i++) if (st.data[i] && Math.hypot(pb.data32F[2 * i] - pred[2 * i], pb.data32F[2 * i + 1] - pred[2 * i + 1]) < (lv > 2 ? 60 : 14)) {
      src.push(pa.data32F[2 * i], pa.data32F[2 * i + 1]); dst.push(pb.data32F[2 * i], pb.data32F[2 * i + 1]); }
    if (!given) pa.delete(); pb.delete(); st.delete(); er.delete();
  }
  function refine(g, H, w, h) {   // at catch time: follow corners into every piece this view overlaps, solve together
    const src = [], dst = [];
    for (const p of pieces) { const a = [], b = []; flow(g, p.g, G.mul(G.inv(p.H), H), a, b, 150);
      for (let i = 0; i < b.length; i += 2) { const q = G.ap(p.H, b[i], b[i + 1]); src.push(a[i], a[i + 1]); dst.push(q.x, q.y); } }
    const r = solve(src, dst); return r && r.inl >= MIN ? r : null;
  }

  /* ---------- page model: the 4 paper edges in page-so-far coordinates ---------- */
  function model() {
    const L = ML; if (!L.top || !L.left) return null;
    const tl = G.meet(L.top, L.left); if (!tl) return null;
    const unit = (l, down) => { let x = l.b, y = -l.a; if (down ? y < 0 : x < 0) { x = -x; y = -y; } return {x, y}; };
    const dT = unit(L.top, false), dL = unit(L.left, true), asp = K.h / K.w;
    const tr = L.right ? G.meet(L.top, L.right) : null;
    const W = tr ? Math.hypot(tr.x - tl.x, tr.y - tl.y) : pieces[0].w / 0.62;
    const TR = tr || {x: tl.x + dT.x * W, y: tl.y + dT.y * W};
    let BL = L.bottom ? G.meet(L.bottom, L.left) : null, BR = L.bottom && L.right ? G.meet(L.bottom, L.right) : null;
    const exact = !!(tr && BL && BR);
    if (!BL) BL = {x: tl.x + dL.x * W * asp, y: tl.y + dL.y * W * asp};
    if (!BR) { const dR = L.right ? unit(L.right, true) : dL; BR = L.bottom && L.right ? G.meet(L.bottom, L.right) : {x: TR.x + dR.x * W * asp, y: TR.y + dR.y * W * asp}; }
    const q = [tl, TR, BR, BL], M = G.quad2quad(q, [{x: 0, y: 0}, {x: 1, y: 0}, {x: 1, y: 1}, {x: 0, y: 1}]);
    return M && {M, q, exact, W: !!tr};
  }
  function addEdges() {   // every piece's paper edges -> page-so-far points, refit the 4 page lines
    acc = {top: [], left: [], right: [], bottom: []}; ML = {};
    for (const p of pieces) for (const s in p.edge) for (const q of p.edge[s]) acc[s].push(G.ap(p.H, q.x, q.y));
    for (const s in acc) if (acc[s].length >= 20) { const l = G.robustLine(acc[s], 2, 20); if (l) ML[s] = l; }
  }
  function adjust() {   // all pieces solved together (piece 1 fixed): fixes the drift a narrow overlap strip leaves
    const n = pieces.length; if (n < 2) return 0;
    const links = [];
    for (let i = 0; i < n; i++) for (let j = i + 1; j < n; j++) {   // pairwise matches near where they should be, RANSAC-clean
      const a = pieces[i], b = pieces[j], src = [], dst = []; flow(a.g, b.g, G.mul(G.inv(b.H), a.H), src, dst);
      const m = src.length / 2; if (m < 15) continue;
      const S = cv.matFromArray(m, 1, cv.CV_32FC2, src), D = cv.matFromArray(m, 1, cv.CV_32FC2, dst), mask = new cv.Mat();
      const Hm = cv.findHomography(S, D, cv.RANSAC, 2.5, mask), L = [];
      for (let k = 0; k < m; k++) if (mask.data[k]) L.push(src[2 * k], src[2 * k + 1], dst[2 * k], dst[2 * k + 1]);
      S.delete(); D.delete(); mask.delete(); Hm.delete();
      if (L.length >= 60) links.push({i, j, L});
    }
    const seen = new Set([0]); for (let k = 0; k < n; k++) for (const l of links) { if (seen.has(l.i)) seen.add(l.j); if (seen.has(l.j)) seen.add(l.i); }
    if (seen.size < n) return {skipped: "not all pieces linked", links: links.map(l => [l.i, l.j, l.L.length / 4])};
    const P = pieces.map(p => p.H.slice(0, 8).map((x, k) => x / p.H[8])), np = 8 * (n - 1), P0 = P.map(h => h.slice());
    const box = pieces.map(p => [[0, 0], [p.w, 0], [p.w, p.h], [0, p.h], [p.w / 2, p.h / 2]]), WP = 0.05;   // weak pull back to where it was
    const res = () => { let e = 0, c = 0; for (const {i, j, L} of links) for (let k = 0; k < L.length; k += 4) {
      const a = G.ap([...P[i], 1], L[k], L[k + 1]), b = G.ap([...P[j], 1], L[k + 2], L[k + 3]); e += (a.x - b.x) ** 2 + (a.y - b.y) ** 2; c++; } return Math.sqrt(e / Math.max(1, c)); };
    let lam = 1e-3, cur = res(); const before = cur;
    for (let it = 0; it < 12; it++) {
      const A = Array.from({length: np}, () => new Float64Array(np)), g = new Float64Array(np);
      const jac = (h, x, y) => { const w = h[6] * x + h[7] * y + 1, u = (h[0] * x + h[1] * y + h[2]) / w, v = (h[3] * x + h[4] * y + h[5]) / w;
        return {u, v, du: [x / w, y / w, 1 / w, 0, 0, 0, -u * x / w, -u * y / w], dv: [0, 0, 0, x / w, y / w, 1 / w, -v * x / w, -v * y / w]}; };
      for (const {i, j, L} of links) for (let k = 0; k < L.length; k += 4) {
        const a = jac(P[i], L[k], L[k + 1]), b = jac(P[j], L[k + 2], L[k + 3]);
        for (const [ru, da, db] of [[a.u - b.u, a.du, b.du], [a.v - b.v, a.dv, b.dv]]) {
          const idx = [], val = [];
          if (i) for (let q = 0; q < 8; q++) { idx.push(8 * (i - 1) + q); val.push(da[q]); }
          if (j) for (let q = 0; q < 8; q++) { idx.push(8 * (j - 1) + q); val.push(-db[q]); }
          for (let x = 0; x < idx.length; x++) { g[idx[x]] += val[x] * ru; for (let y = 0; y < idx.length; y++) A[idx[x]][idx[y]] += val[x] * val[y]; }
        }
      }
      for (let q = 1; q < n; q++) for (const [x, y] of box[q]) {
        const a = jac(P[q], x, y), b0 = G.ap([...P0[q], 1], x, y);
        for (const [ru, da] of [[a.u - b0.x, a.du], [a.v - b0.y, a.dv]]) for (let x1 = 0; x1 < 8; x1++) {
          const I = 8 * (q - 1) + x1; g[I] += WP * WP * da[x1] * ru; for (let y1 = 0; y1 < 8; y1++) A[I][8 * (q - 1) + y1] += WP * WP * da[x1] * da[y1]; }
      }
      const M = A.map((row, r) => { const c = Array.from(row); c[r] += lam * (row[r] || 1e-12); c.push(-g[r]); return c; });
      for (let c = 0; c < np; c++) { let p = c; for (let r = c + 1; r < np; r++) if (Math.abs(M[r][c]) > Math.abs(M[p][c])) p = r;
        [M[c], M[p]] = [M[p], M[c]]; if (!M[c][c]) return before;
        for (let r = 0; r < np; r++) if (r !== c) { const f = M[r][c] / M[c][c]; if (f) for (let k = c; k <= np; k++) M[r][k] -= f * M[c][k]; } }
      const old = P.map(h => h.slice());
      for (let q = 1; q < n; q++) for (let k = 0; k < 8; k++) P[q][k] += M[8 * (q - 1) + k][np] / M[8 * (q - 1) + k][8 * (q - 1) + k];
      const nw = res(); if (nw < cur) { cur = nw; lam /= 3; if (before - nw < 1e-4) break; } else { for (let q = 0; q < n; q++) P[q] = old[q]; lam *= 5; }
    }
    const moved = Math.max(...pieces.map((p, k) => Math.max(...box[k].map(([x, y]) => { const a = G.ap([...P[k], 1], x, y), b = G.ap([...P0[k], 1], x, y); return Math.hypot(a.x - b.x, a.y - b.y); }))));
    if (moved > 0.06 * pieces[0].w) return {skipped: "moved too far " + moved.toFixed(1), before, after: cur};
    pieces.forEach((p, k) => { if (k) p.H = [...P[k], 1]; });
    return {before, after: cur, moved: +moved.toFixed(2), links: links.map(l => [l.i, l.j, l.L.length / 4])};
  }
  function byEdges(e, b, w, h) {   // blank corner box: corner + 2 edges + the zoom of the last view -> placement
    const m = model(); if (!m || !m.W || !b.corner || !e.C[b.corner]) return null;
    const side = b.corner[1] === "l" ? "left" : "right", ls = e.L[side]; if (!ls || !ML[side]) return null;
    const ref = prev && prev.H ? prev.H : pieces[pieces.length - 1].H, s = Math.sqrt(Math.abs(ref[0] * ref[4] - ref[1] * ref[3]));
    const fa = Math.atan2(-ls.a, ls.b), ma = Math.atan2(-ML[side].a, ML[side].b);
    let rot = ma - fa; while (rot > Math.PI / 2) rot -= Math.PI; while (rot < -Math.PI / 2) rot += Math.PI;
    if (Math.abs(rot) > 0.2) return null;
    const c = Math.cos(rot) * s, sn = Math.sin(rot) * s, P = e.C[b.corner], Q = m.q[{tl: 0, tr: 1, br: 2, bl: 3}[b.corner]];
    return {H: [c, -sn, Q.x - (c * P.x - sn * P.y), sn, c, Q.y - (sn * P.x + c * P.y), 0, 0, 1], inl: 0, how: "edges"};
  }

  /* ---------- one frame ---------- */
  async function frame(bmp, id) {
    const t0 = performance.now(), ms = {}, gen0 = gen;
    const g = await grey(bmp), w = g.cols, h = g.rows, o = g.data; ms.dec = performance.now() - t0;
    if (gen0 !== gen) { g.delete(); bmp.close?.(); return send({t: "res", id, wait: true}); }   // restarted meanwhile
    let t = performance.now(); const s = sharpness(o, w, h), e = edges(o, w, h); ms.edge = performance.now() - t;
    sh.push(s); if (sh.length > 3) sh.shift();
    focusTop = Math.max(s, focusTop * 0.97);   // best focus seen lately (fades in ~2 s, so a plain area can still pass)
    const sharpOK = sh.length === 3 && Math.min(...sh) >= 90 && Math.max(...sh) <= Math.min(...sh) * 1.12 && s >= 0.8 * focusTop;   // focus settled, not blurrier than lately
    const nb = B.find(b => !b.done), r = {t: "res", id, sharp: s, sharpOK, edges: Object.keys(e.L), corners: Object.keys(e.C), next: nb ? nb.n : 0};
    let keep = false, pl = null, f = null;
    if (kind === "card") {
      const q = ["tl", "tr", "br", "bl"].map(c => e.C[c]);
      if (q.every(Boolean)) {
        const mv = lastCorners ? Math.max(...q.map((p, i) => Math.hypot(p.x - lastCorners[i].x, p.y - lastCorners[i].y))) / w : 1;
        lastCorners = q; r.steady = mv < 0.012; r.found = true;
        if (r.steady && sharpOK) { B[0].done = true; r.caught = 1; r.page = {bmp, quad: q.map(p => ({x: p.x / w, y: p.y / h}))}; keep = true; }
      } else lastCorners = null;
      ms.total = performance.now() - t0; r.ms = ms; g.delete();
      if (r.page) send(r, [bmp]); else { bmp.close?.(); send(r); }
      return;
    }
    t = performance.now(); const pts = corners(g); ms.gftt = performance.now() - t;
    t = performance.now();
    if (pieces.length) {
      if (prev && prev.H) pl = track(g);
      if (!pl) { const t1 = performance.now(); f = feats(g); ms.orb = performance.now() - t1; pl = relocate(f); }
      if (!pl && nb) pl = byEdges(e, nb, w, h);
    }
    ms.match = performance.now() - t - (ms.orb || 0);
    let steady = false;
    if (!pieces.length) {   // the first box: find the top-left corner
      const c = e.C.tl; steady = !!(c && lastC && Math.hypot(c.x - lastC.x, c.y - lastC.y) / w < 0.012); lastC = c || null;
      r.found = !!c; r.steady = steady;
      if (c && c.x < w * 0.5 && c.y < h * 0.5 && steady && sharpOK) { pl = {H: I3.slice(), inl: 0, how: "anchor"}; keep = true; }
    } else if (pl) {
      lostN = 0; r.inl = pl.inl; r.how = pl.how;
      const cc = G.ap(pl.H, w / 2, h / 2); steady = !!(lastC && Math.hypot(cc.x - lastC.x, cc.y - lastC.y) / w < 0.012); lastC = cc; r.steady = steady;
      const m = model();
      if (m) {
        const Guv = G.mul(m.M, pl.H), ins = 0.02, foot = [[ins, ins], [1 - ins, ins], [1 - ins, 1 - ins], [ins, 1 - ins]].map(([x, y]) => G.ap(Guv, x * w, y * h));
        r.G = Guv.map(x => x / Guv[8]); r.foot = foot; r.wh = [w, h]; r.exact = m.exact;
        if (nb) {
          const cov = G.covers(foot, nb); r.cov = +cov.toFixed(2);
          const need = nb.corner ? !!e.C[nb.corner] && (nb.corner === "tr" || cov >= 0.6)
            : ((nb.edges.left && e.L.left) || (nb.edges.right && e.L.right)) && cov >= 0.95;
          r.need = need;
          if (need && steady && sharpOK) keep = true;
        }
      }
    } else { lostN++; r.lost = lostN; lastC = null; }
    if (keep && pieces.length && pl.how !== "edges") {   // tighten the placement against every piece it overlaps
      t = performance.now(); const rf = refine(g, pl.H, w, h); if (rf) pl = {...rf, how: pl.how}; ms.refine = performance.now() - t;
    }
    if (keep) {
      if (!f) { t = performance.now(); f = feats(g); ms.orb = performance.now() - t; }
      const edge = {}; for (const k in e.L) edge[k] = e.L[k].pts;
      const piece = {bmp, f, g, H: pl.H, w, h, fw: bmp.width, fh: bmp.height, sharp: s, how: pl.how, edge};
      pieces.push(piece); addEdges(); nb.done = true; r.caught = nb.n; r.how = pl.how;
      r.preview = preview(); drop(); prev = {g, pts, H: pl.H, kept: true};
      r.done = !B.some(b => !b.done);
      if (debug) { const fg = fullGrey(piece); r.dbg = {n: nb.n, w: piece.fw, h: piece.fh, data: fg.data.buffer}; ms.total = performance.now() - t0; r.ms = ms; send(r, [fg.data.buffer, ...(r.preview ? [r.preview.data.buffer] : [])]); return; }
    } else {
      f?.des.delete();
      if (pl) { const H0 = prev && prev.H; drop(); prev = {g, pts, H: pl.H, H0, kept: false}; }
      else { g.delete(); pts.delete(); if (prev && (prev.miss = (prev.miss || 0) + 1) > 8) drop(); }   // keep the last good frame ~1 s
      bmp.close?.();
    }
    r.done = !B.some(b => !b.done);
    ms.total = performance.now() - t0; r.ms = ms;
    send(r, r.preview ? [r.preview.data.buffer] : []);
  }
  function preview() {   // small page picture for the map: what's been caught so far
    const m = model(); if (!m) return null;
    const pw = 120, ph = Math.round(pw * K.h / K.w), S = [pw, 0, 0, 0, ph, 0, 0, 0, 1], img = new Uint8ClampedArray(pw * ph * 4);
    for (const p of pieces) {
      const Hm = cv.matFromArray(3, 3, cv.CV_64F, G.mul(S, G.mul(m.M, p.H))), dst = new cv.Mat();
      cv.warpPerspective(p.g, dst, Hm, new cv.Size(pw, ph), cv.INTER_AREA, cv.BORDER_CONSTANT, new cv.Scalar(0));
      for (let i = 0; i < pw * ph; i++) { const v = dst.data[i]; if (v) { img[i * 4] = img[i * 4 + 1] = img[i * 4 + 2] = v; img[i * 4 + 3] = 255; } }
      Hm.delete(); dst.delete();
    }
    return {w: pw, h: ph, data: img};
  }

  /* ---------- the end: full-resolution pieces -> one page ---------- */
  function fullGrey(p) {
    const c = new OffscreenCanvas(p.fw, p.fh), x = c.getContext("2d", {willReadFrequently: true}); x.drawImage(p.bmp, 0, 0);
    const d = x.getImageData(0, 0, p.fw, p.fh).data, o = new Uint8Array(p.fw * p.fh);
    for (let i = 0, j = 0; j < o.length; i += 4, j++) o[j] = (d[i] * 77 + d[i + 1] * 150 + d[i + 2] * 29) >> 8;
    return {data: o, w: p.fw, h: p.fh};
  }
  function featherMap(w, h) {   // 0 at the piece's edge -> 1 inside (smooth), so overlaps cross-fade
    if (wmCache && wmCache.cols === w && wmCache.rows === h) return wmCache;
    wmCache?.delete(); const m = new cv.Mat(h, w, cv.CV_32FC1), d = m.data32F, F = 0.16 * Math.min(w, h);
    for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) { const t = Math.min(1, Math.min(x + .5, w - x - .5, y + .5, h - y - .5) / F); d[y * w + x] = t * t * (3 - 2 * t); }
    return (wmCache = m);
  }
  function blend(OW, OH, toOut) {   // toOut(p) = 3x3 full-res piece -> output
    const accv = new Float32Array(OW * OH), wsum = new Float32Array(OW * OH), size = new cv.Size(OW, OH), foot = [];
    const top = Math.max(...pieces.map(p => p.sharp));
    pieces.forEach((p, k) => {
      const fg = fullGrey(p), src = new cv.Mat(p.fh, p.fw, cv.CV_8UC1); src.data.set(fg.data);
      const Hf = toOut(p), Hm = cv.matFromArray(3, 3, cv.CV_64F, Hf), gi = new cv.Mat(), wi = new cv.Mat();
      cv.warpPerspective(src, gi, Hm, size, cv.INTER_LINEAR, cv.BORDER_CONSTANT, new cv.Scalar(0));
      cv.warpPerspective(featherMap(p.fw, p.fh), wi, Hm, size, cv.INTER_LINEAR, cv.BORDER_CONSTANT, new cv.Scalar(0));
      const G8 = gi.data, W = wi.data32F, q = (p.sharp / top) ** 2 * (p.how === "edges" ? 0.3 : 1);
      let gain = 1;
      if (k) {   // light match: paper brightness in the overlap
        let a = 0, b = 0;
        for (let i = 0; i < G8.length; i += 3) if (W[i] > 0.05 && wsum[i] > 0.05) { const m = accv[i] / wsum[i]; if (m > 120 && G8[i] > 120) { a += m; b += G8[i]; } }
        if (b) gain = Math.min(1.25, Math.max(0.8, a / b));
      }
      for (let i = 0; i < G8.length; i++) { const wv = W[i] * q; if (wv > 0) { accv[i] += G8[i] * gain * wv; wsum[i] += wv; } }
      foot.push([[0, 0], [p.fw, 0], [p.fw, p.fh], [0, p.fh]].map(([x, y]) => G.ap(Hf, x, y)));
      src.delete(); Hm.delete(); gi.delete(); wi.delete();
    });
    const g8 = new cv.Mat(OH, OW, cv.CV_8UC1), gd = g8.data; let miss = 0;
    for (let i = 0; i < OW * OH; i++) gd[i] = wsum[i] > 1e-4 ? accv[i] / wsum[i] : (miss++, 255);
    const bg = paperLight(g8), img = new Uint8ClampedArray(OW * OH * 4);
    for (let i = 0; i < OW * OH; i++) { img[i * 4] = img[i * 4 + 1] = img[i * 4 + 2] = Math.min(255, gd[i] * 235 / Math.max(40, bg[i])); img[i * 4 + 3] = 255; }
    g8.delete();
    return {img, miss: miss / (OW * OH), foot};
  }
  function paperLight(g8) {   // the paper's own light (words taken out, smoothed): dividing by it removes the corner shading
    const sw = Math.max(8, Math.round(g8.cols / 8)), sh2 = Math.max(8, Math.round(g8.rows / 8)), s = new cv.Mat(), big = new cv.Mat();
    cv.resize(g8, s, new cv.Size(sw, sh2), 0, 0, cv.INTER_AREA);
    cv.dilate(s, s, cv.Mat.ones(5, 5, cv.CV_8U)); cv.GaussianBlur(s, s, new cv.Size(9, 9), 0);
    cv.resize(s, big, new cv.Size(g8.cols, g8.rows), 0, 0, cv.INTER_LINEAR);
    const out = Uint8Array.from(big.data); s.delete(); big.delete(); return out;
  }
  function finish() {
    if (!pieces.length) return send({t: "page", none: true});
    const t0 = performance.now(), adj = adjust(); addEdges();
    const m = model(), k = p => G.scale(p.w / p.fw);
    let r;
    if (m && m.exact) {   // the whole paper outline is known: straight onto a Letter page
      const P = G.mul([K.w, 0, 0, 0, K.h, 0, 0, 0, 1], m.M), b = blend(K.w, K.h, p => G.mul(P, G.mul(p.H, k(p))));
      r = {t: "page", w: K.w, h: K.h, data: b.img, miss: b.miss, foot: b.foot, exact: true};
    } else {   // "Use what I have": everything seen, plus a best-guess outline to fix by hand
      let x0 = 1e9, y0 = 1e9, x1 = -1e9, y1 = -1e9;
      for (const p of pieces) for (const [x, y] of [[0, 0], [p.w, 0], [p.w, p.h], [0, p.h]]) { const q = G.ap(p.H, x, y); x0 = Math.min(x0, q.x); y0 = Math.min(y0, q.y); x1 = Math.max(x1, q.x); y1 = Math.max(y1, q.y); }
      const z = Math.min(pieces[0].fw / pieces[0].w, 2600 / Math.max(x1 - x0, y1 - y0)), T = [z, 0, -z * x0, 0, z, -z * y0, 0, 0, 1];
      const OW = Math.round((x1 - x0) * z), OH = Math.round((y1 - y0) * z), b = blend(OW, OH, p => G.mul(T, G.mul(p.H, k(p))));
      const quad = m ? m.q.map(p => { const q = G.ap(T, p.x, p.y); return {x: Math.min(1, Math.max(0, q.x / OW)), y: Math.min(1, Math.max(0, q.y / OH))}; }) : null;
      r = {t: "page", w: OW, h: OH, data: b.img, miss: b.miss, foot: b.foot, exact: false, quad};
    }
    r.ms = performance.now() - t0; r.pieces = pieces.map(p => ({how: p.how, sharp: p.sharp, H: p.H, w: p.w, h: p.h}));
    r.adjust = adj; if (debug) { r.q = m && m.q; r.lines = ML; }
    send(r, [r.data.buffer]);
  }

  function handle(m) {
    try {
      if (m.t === "start") reset(m.kind, m.debug);
      else if (m.t === "frame") { if (!cv) { m.bmp.close?.(); return send({t: "res", id: m.id, wait: true}); } frame(m.bmp, m.id).catch(err => send({t: "error", id: m.id, error: String(err && err.message || err)})); }
      else if (m.t === "finish") finish();
    } catch (err) { send({t: "error", id: m.id, error: String(err && err.message || err)}); }
  }
  if (isWorker) self.onmessage = e => handle(e.data);
  else self.WandWorker = {handle, set out(f) { out = f; }};
  init();
})();
