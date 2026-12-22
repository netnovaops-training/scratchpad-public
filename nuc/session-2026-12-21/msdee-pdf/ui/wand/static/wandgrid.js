/* WAND-12-21: page geometry for the wand scan, shared by wand.js (page) and wandworker.js (Web Worker).
   Letter = 6 boxes, 2 across x 3 down, ~15 % overlap, taken in "wand order": top-left, top-right, middle-right,
   middle-left, bottom-left, bottom-right (a snake, so every box overlaps the one before it). Every box touches the
   left or right paper edge; the 4 corner boxes must see their corner (Jason 12-21: in blank areas the paper's
   edges place the piece). Business card = 1 box (whole card in view).
   Also small math helpers (3x3 homographies, robust line fit) so both sides use the same numbers. */
(function (root) {
  const OV = 0.15;
  const KINDS = {
    letter: {w: 1700, h: 2200, cols: 2, rows: 3, label: "Letter page"},   // 8.5 x 11 in at 200 dpi
    card: {w: 700, h: 400, cols: 1, rows: 1, label: "Business card"},     // 3.5 x 2 in at 200 dpi
  };
  function boxes(kind) {   // u, v = 0..1 across / down the page
    const k = KINDS[kind] || KINDS.letter, bw = 1 / (k.cols - (k.cols - 1) * OV), bh = 1 / (k.rows - (k.rows - 1) * OV), out = [];
    for (let r = 0; r < k.rows; r++) for (let i = 0; i < k.cols; i++) {
      const c = r % 2 ? k.cols - 1 - i : i, u0 = c * bw * (1 - OV), v0 = r * bh * (1 - OV);
      const e = {top: r === 0, bottom: r === k.rows - 1, left: c === 0, right: c === k.cols - 1};
      const vv = e.top ? "t" : e.bottom ? "b" : "", corner = k.rows > 1 && vv ? vv + (e.left ? "l" : "r") : null;
      out.push({n: out.length + 1, r, c, u0, v0, u1: Math.min(1, u0 + bw), v1: Math.min(1, v0 + bh), edges: e, corner});
    }
    return out;
  }
  const say = {tl: "top-left corner", tr: "top-right corner", bl: "bottom-left corner", br: "bottom-right corner"};
  function where(b, prev) {   // words for "go to the next box"
    if (b.corner && b.n === 1) return "Point the phone at the " + say[b.corner] + " of the paper";
    const dir = !prev ? "" : b.c > prev.c ? "right" : b.c < prev.c ? "left" : "down";
    if (b.corner) return `Slide ${dir} to the ${say[b.corner]}`;
    return `Slide ${dir} a little`;
  }

  /* ---- 3x3 matrices as flat arrays [a b c d e f g h i] ---- */
  const mul = (A, B) => [0, 1, 2].flatMap(r => [0, 1, 2].map(c => A[r * 3] * B[c] + A[r * 3 + 1] * B[3 + c] + A[r * 3 + 2] * B[6 + c]));
  function inv(m) {
    const [a, b, c, d, e, f, g, h, i] = m, A = e * i - f * h, B = -(d * i - f * g), C = d * h - e * g, det = a * A + b * B + c * C;
    if (!det) return null;
    return [A, -(b * i - c * h), b * f - c * e, B, a * i - c * g, -(a * f - c * d), C, -(a * h - b * g), a * e - b * d].map(x => x / det);
  }
  const ap = (m, x, y) => { const w = m[6] * x + m[7] * y + m[8]; return {x: (m[0] * x + m[1] * y + m[2]) / w, y: (m[3] * x + m[4] * y + m[5]) / w}; };
  const scale = k => [k, 0, 0, 0, k, 0, 0, 0, 1];
  function quad2quad(s, d) {   // homography mapping 4 points s -> d
    const A = [], b = [];
    for (let i = 0; i < 4; i++) { const {x, y} = s[i], {x: u, y: v} = d[i];
      A.push([x, y, 1, 0, 0, 0, -u * x, -u * y]); b.push(u); A.push([0, 0, 0, x, y, 1, -v * x, -v * y]); b.push(v); }
    for (let c = 0; c < 8; c++) { let p = c; for (let r = c + 1; r < 8; r++) if (Math.abs(A[r][c]) > Math.abs(A[p][c])) p = r;
      [A[c], A[p]] = [A[p], A[c]]; [b[c], b[p]] = [b[p], b[c]];
      if (!A[c][c]) return null;
      for (let r = 0; r < 8; r++) if (r !== c) { const f = A[r][c] / A[c][c]; for (let k = c; k < 8; k++) A[r][k] -= f * A[c][k]; b[r] -= f * b[c]; } }
    return [...b.map((v, i) => v / A[i][i]), 1];
  }
  function inPoly(p, P) { let o = false; for (let i = 0, j = P.length - 1; i < P.length; j = i++)
    if ((P[i].y > p.y) !== (P[j].y > p.y) && p.x < (P[j].x - P[i].x) * (p.y - P[i].y) / (P[j].y - P[i].y) + P[i].x) o = !o; return o; }
  function covers(P, b, n = 6) {   // share of box b (u/v) inside polygon P (u/v)
    let k = 0; for (let i = 0; i < n; i++) for (let j = 0; j < n; j++)
      if (inPoly({x: b.u0 + (b.u1 - b.u0) * (i + .5) / n, y: b.v0 + (b.v1 - b.v0) * (j + .5) / n}, P)) k++;
    return k / (n * n);
  }

  /* ---- lines: {a, b, c} with a*x + b*y + c = 0, (a, b) unit ---- */
  function fit(pts) {   // total least squares
    const n = pts.length; let mx = 0, my = 0; for (const p of pts) { mx += p.x; my += p.y; } mx /= n; my /= n;
    let sxx = 0, syy = 0, sxy = 0; for (const p of pts) { const dx = p.x - mx, dy = p.y - my; sxx += dx * dx; syy += dy * dy; sxy += dx * dy; }
    const t = 0.5 * Math.atan2(2 * sxy, sxx - syy), a = -Math.sin(t), b = Math.cos(t);
    return {a, b, c: -(a * mx + b * my)};
  }
  const dist = (L, p) => Math.abs(L.a * p.x + L.b * p.y + L.c);
  function robustLine(pts, tol = 1.5, minIn = 25) {   // RANSAC on 2 points, then refit on the inliers twice
    if (pts.length < minIn) return null;
    let best = null, bestN = 0, seed = 12345; const rnd = () => (seed = (seed * 1103515245 + 12345) & 0x7fffffff) / 0x7fffffff;
    for (let it = 0; it < 60; it++) {
      const p = pts[(rnd() * pts.length) | 0], q = pts[(rnd() * pts.length) | 0], dx = q.x - p.x, dy = q.y - p.y, l = Math.hypot(dx, dy);
      if (l < 10) continue;
      const L = {a: -dy / l, b: dx / l, c: (dy * p.x - dx * p.y) / l}; let n = 0; for (const r of pts) if (dist(L, r) < tol * 2) n++;
      if (n > bestN) { bestN = n; best = L; }
    }
    if (!best || bestN < minIn) return null;
    let L = best, inl = pts;
    for (let k = 0; k < 2; k++) { inl = pts.filter(r => dist(L, r) < tol * (k ? 1 : 2)); if (inl.length < minIn) return null; L = fit(inl); }
    L.n = inl.length; L.share = inl.length / pts.length; return L;
  }
  function meet(L, M) { const d = L.a * M.b - M.a * L.b; if (Math.abs(d) < 1e-6) return null;
    return {x: (L.b * M.c - M.b * L.c) / d, y: (M.a * L.c - L.a * M.c) / d}; }
  function mapLine(L, m, span) {   // line through mapped points: sample 2 points on L inside span (frame), map with m
    const pts = []; const {w, h} = span;
    if (Math.abs(L.b) > Math.abs(L.a)) for (const x of [0, w]) pts.push({x, y: -(L.a * x + L.c) / L.b});
    else for (const y of [0, h]) pts.push({x: -(L.b * y + L.c) / L.a, y});
    const [p, q] = pts.map(r => ap(m, r.x, r.y)), dx = q.x - p.x, dy = q.y - p.y, l = Math.hypot(dx, dy);
    return {a: -dy / l, b: dx / l, c: (dy * p.x - dx * p.y) / l};
  }
  root.WandGrid = {OV, KINDS, boxes, where, mul, inv, ap, scale, quad2quad, inPoly, covers, fit, robustLine, meet, mapLine, dist};
})(globalThis);
