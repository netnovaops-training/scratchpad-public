/* textlayout.js: plain maths for the reader, no browser parts, so it can be tested in Node.
   uneven/bend/unbend = curled paper; lines -> rows, columns, tables, headings, lists -> Markdown. */
export const box = i => { const X = i.poly.map(p => p[0]), Y = i.poly.map(p => p[1]), x = Math.min(...X), y = Math.min(...Y); return {text: i.text, score: i.score, x: Math.round(x), y: Math.round(y), w: Math.round(Math.max(...X) - x), h: Math.round((Math.hypot(i.poly[3][0] - i.poly[0][0], i.poly[3][1] - i.poly[0][1]) + Math.hypot(i.poly[2][0] - i.poly[1][0], i.poly[2][1] - i.poly[1][1])) / 2), cy: Y.reduce((a, b) => a + b) / 4}; };
const slope = p => ({w: p[1][0] - p[0][0], s: ((p[1][1] - p[0][1]) + (p[2][1] - p[3][1])) / 2 / Math.max(1, p[1][0] - p[0][0]), x: (p[0][0] + p[1][0]) / 2, y: (p[0][1] + p[3][1] + p[1][1] + p[2][1]) / 4, h: Math.hypot(p[3][0] - p[0][0], p[3][1] - p[0][1])});
const med = a => { const s = [...a].sort((x, y) => x - y); return s.length ? s[s.length >> 1] : 0; };
export const worth = I => I.reduce((n, i) => n + i.text.length * i.score * i.score, 0);
/** Curled? The paper's own edges already made the page straight, so its lines should not lean. Measured 12-22: flat pages 0 to 3 thousandths, a curled page 23 to 46. A box too tall for its words is two lines read as one. */
export function uneven(I) {
  const S = I.map(i => ({...slope(i.poly), n: i.text.length})).filter(s => s.w > 6 * s.h); if (S.length < 3) return false;
  return S.filter(s => Math.abs(s.s) > .011).length > S.length * .3 || S.filter(s => s.n > 30 && s.w / s.h / s.n < .29).length >= 1;
}
function solve(A, b) { const n = b.length, M = A.map((r, i) => [...r, b[i]]);
  for (let c = 0; c < n; c++) { let p = c; for (let r = c + 1; r < n; r++) if (Math.abs(M[r][c]) > Math.abs(M[p][c])) p = r; [M[c], M[p]] = [M[p], M[c]]; if (Math.abs(M[c][c]) < 1e-12) return null; for (let r = 0; r < n; r++) if (r !== c) { const f = M[r][c] / M[c][c]; for (let k = c; k <= n; k++) M[r][k] -= f * M[c][k]; } }
  return M.map((r, i) => r[n] / r[i]); }
/** Slope of every short line -> how far down each point of the page has moved. x and y run 0..1. */
export function bend(I, W, H) {
  let S = I.map(i => slope(i.poly)).filter(s => s.w > 2.5 * s.h && Math.abs(s.s) < .35); if (S.length < 8) return null;
  const F = s => { const x = s.x / W, y = s.y / H; return [1, x, x * x, y, x * y]; }; let c = null;
  for (let k = 0; k < 3; k++) {
    const A = Array.from({length: 5}, () => Array(5).fill(0)), b = Array(5).fill(0);
    for (const s of S) { const f = F(s); for (let i = 0; i < 5; i++) { b[i] += s.w * f[i] * s.s; for (let j = 0; j < 5; j++) A[i][j] += s.w * f[i] * f[j]; } }
    for (let i = 0; i < 5; i++) A[i][i] += (i ? .02 : 1e-6) * A[0][0] * (i > 2 ? 1 : .1); c = solve(A, b); if (!c) return null;
    const e = S.map(s => Math.abs(F(s).reduce((n, v, i) => n + v * c[i], 0) - s.s)), t = Math.max(.006, 2.5 * med(e)), keep = S.filter((s, i) => e[i] < t); if (keep.length < 8 || keep.length === S.length) break; S = keep;
  }
  return (x, y) => { const u = x / W, v = y / H; return W * (u * (c[0] + v * c[3]) + u * u / 2 * (c[1] + v * c[4]) + u * u * u / 3 * c[2]); };
}
export function unbend(src, W, H, f) {   // each column slides up or down, so letters stay sharp
  const out = new Uint8ClampedArray(W * H * 4).fill(255), mid = f(W / 2, H / 2);
  for (let x = 0; x < W; x++) for (let y = 0; y < H; y++) { const q = y + f(x, y) - mid, a = Math.floor(q), t = q - a; if (a < 0 || a + 1 >= H) continue; const i = (a * W + x) * 4, j = i + W * 4, o = (y * W + x) * 4; for (let k = 0; k < 3; k++) out[o + k] = src[i + k] * (1 - t) + src[j + k] * t; }
  return out;
}
/** English and Spanish letters, digits and common signs; the reader also knows Greek and Chinese, which only show up by mistake here. */
export const latin = t => t.replace(/[^\u0020-\u024f\u2010-\u2026\u2030\u2032\u2033\u20ac\u2122\u25a0-\u25cf\u2713\u2714]/g, "").replace(/ {3,}/g, "  ").trim();
/* ---------- comparing two readings ---------- */
const sq = t => t.replace(/\s+/g, "");
export const same = (a, b) => sq(a) === sq(b);
export const spaces = (a, b) => (b.split(" ").length > a.split(" ").length ? b : a);
export const exact = t => /\d{2}|@|www\.|https?:|\$/.test(t);   // a wrong digit or letter here matters
export function near(a, b) { a = sq(a); b = sq(b); if (Math.abs(a.length - b.length) > 3) return false; let p = [...Array(b.length + 1).keys()]; for (let i = 1; i <= a.length; i++) { const q = [i]; for (let j = 1; j <= b.length; j++) q.push(Math.min(p[j] + 1, q[j - 1] + 1, p[j - 1] + (a[i - 1] !== b[j - 1]))); p = q; } return p[b.length] <= Math.max(2, a.length * .15); }
/* ---------- lines -> Markdown ---------- */
const mark = l => l.ok === false ? `${l.text} [unclear]` : l.text;
export function rowsOf(L) {
  const R = []; for (const l of [...L].sort((a, b) => a.cy - b.cy)) { const r = R.find(r => Math.abs(r.cy - l.cy) < .5 * Math.min(r.h, l.h) + 2 && r.c.every(o => l.x > o.x + o.w - l.h * .5 || o.x > l.x + l.w - l.h * .5)); if (r) { r.c.push(l); r.cy = r.c.reduce((n, o) => n + o.cy, 0) / r.c.length; r.h = Math.max(r.h, l.h); } else R.push({cy: l.cy, h: l.h, c: [l]}); }
  for (const r of R) r.c.sort((a, b) => a.x - b.x); return R.sort((a, b) => a.cy - b.cy);
}
function columns(L, W) {   // two real columns: a clear gap down the middle with long lines on both sides
  let best = null; for (let x = W * .3; x < W * .7; x += W * .01) { const cross = L.filter(l => l.x < x && l.x + l.w > x).length, a = L.filter(l => l.x + l.w <= x), b = L.filter(l => l.x >= x); if (cross <= L.length * .08 && a.length > 5 && b.length > 5 && med(a.map(l => l.text.length)) > 18 && med(b.map(l => l.text.length)) > 18 && (!best || cross < best.cross)) best = {cross, x}; }
  if (!best) return [L]; const top = L.filter(l => l.x < best.x && l.x + l.w > best.x), rest = L.filter(l => !top.includes(l)); return [top, rest.filter(l => l.x + l.w <= best.x), rest.filter(l => l.x >= best.x)].filter(g => g.length);
}
export function toMd(page) {
  const out = [], tall = med(page.lines.filter(l => l.text.length > 12).map(l => l.h)) || med(page.lines.map(l => l.h));
  for (const g of columns(page.lines, page.w)) {
    const R = rowsOf(g), hm = tall, right = Math.max(...g.map(l => l.x + l.w)); let para = "", prev = null, i = 0; const flush = () => { if (para) out.push(para, ""); para = ""; };
    while (i < R.length) {
      let j = i; while (j < R.length && R[j].c.length >= 2 && (j === i || (R[j].cy - R[j - 1].cy < 3 * hm && Math.abs(R[j].c.length - R[i].c.length) <= 1))) j++;
      if (j - i >= 2) {   // rows with the same columns = a table
        flush(); const cols = []; for (const r of R.slice(i, j)) for (const c of r.c) { const k = cols.find(k => Math.abs(k.x - c.x) < 2.2 * hm); if (k) k.x = (k.x * k.n + c.x) / ++k.n; else cols.push({x: c.x, n: 1}); } cols.sort((a, b) => a.x - b.x);
        const T = R.slice(i, j).map(r => { const row = cols.map(() => ""); for (const c of r.c) { const k = cols.reduce((b, q, n) => Math.abs(q.x - c.x) < Math.abs(cols[b].x - c.x) ? n : b, 0); row[k] = (row[k] ? row[k] + " " : "") + mark(c).replace(/\|/g, "/"); } return row; });
        out.push(`| ${T[0].join(" | ")} |`, `|${cols.map(() => " --- |").join("")}`, ...T.slice(1).map(r => `| ${r.join(" | ")} |`), ""); i = j; prev = null; continue;
      }
      const r = R[i], t = r.c.map(mark).join("  "), h = med(r.c.map(c => c.h)), gap = prev ? r.cy - prev.cy : 0, item = /^(?:[•●▪◦*·\-–]|\(?\d{1,2}[.)]|[a-z][.)])\s*\S/.test(t);
      if (h > 1.2 * hm && t.length < 70 && /[A-Za-z]{3}/.test(t)) { flush(); out.push(`${out.some(l => l.startsWith("# ")) ? "##" : "#"} ${t}`, ""); }
      else if (item) { flush(); out.push(t.replace(/^[•●▪◦*·–]\s*/, "- ").replace(/^\(?(\d{1,2})[.)]\s*/, "$1. ")); if (!R[i + 1] || !/^(?:[•●▪◦*·\-–]|\(?\d{1,2}[.)])/.test(R[i + 1].c[0].text)) out.push(""); }
      else if (para && prev && prev.len > 44 && gap < 1.9 * hm && prev.end > right - W40(right, r) && Math.abs(prev.x - r.c[0].x) < 2 * hm) para = para.endsWith("-") && /^[a-z]/.test(t) ? para.slice(0, -1) + t : para + " " + t;
      else { if (para && prev && gap < 1.9 * hm) { para += "  \n" + t; } else { flush(); para = t; } }
      prev = {cy: r.cy, x: r.c[0].x, end: r.c.at(-1).x + r.c.at(-1).w, len: t.length}; i++;
    }
    flush();
  }
  return out.join("\n").replace(/\n{3,}/g, "\n\n").trim();
}
const W40 = (right, r) => .16 * (right - r.c[0].x);   // the line before ran nearly to the right edge: same paragraph
