/* ocrworker.js (12-22, Jason: "all I need is basically just the text of the paper"): reads a page inside the phone. Built from src-ocrworker.js by build.sh.
   in  {t:"read", id, bmp}            a flat page picture (ImageBitmap). It is closed after reading; nothing is stored or sent.
   out {t:"ready"} | {t:"page", id, w, h, lines:[{text,score,x,y,w,h,ok}], bent, ms} | {t:"error", id, error}
   Reader: PaddleOCR v6 tiny (Apache-2.0) on ONNX Runtime (MIT), chosen by test 12-22: 0 to 0.3 % wrong letters, 6 MB, about 2 s a page on a PC; tesseract had 0.2 to 11 %.
   Bent paper: neighbouring long lines run together. So the page is first read in 9 overlapping pieces, the slope of every line gives the bend, the page is flattened, then read whole. */
import { PaddleOCR } from "@paddleocr/paddleocr-js";
import * as L from "./textlayout.js";
let ocr = null, making = null;
const PAGE = {textDetLimitSideLen: 1280, textDetLimitType: "max"};
const asset = n => ({url: `${self.location.origin}/ocr/${n}.tar`});
function load() {
  return making ||= PaddleOCR.create({textDetectionModelName: "PP-OCRv6_tiny_det", textDetectionModelAsset: asset("PP-OCRv6_tiny_det"), textRecognitionModelName: "PP-OCRv6_tiny_rec", textRecognitionModelAsset: asset("PP-OCRv6_tiny_rec"),
    textRecognitionBatchSize: 4, ortOptions: {backend: "wasm", wasmPaths: self.location.origin + "/ocr/", numThreads: self.crossOriginIsolated ? 2 : 1, simd: true}}).then(o => { ocr = o; });
}
const data = (bmp, x = 0, y = 0, w = bmp.width, h = bmp.height, k = 1) => { const c = new OffscreenCanvas(Math.round(w * k), Math.round(h * k)), g = c.getContext("2d", {willReadFrequently: true}); g.fillStyle = "#fff"; g.fillRect(0, 0, c.width, c.height); g.imageSmoothingQuality = "high"; g.drawImage(bmp, x, y, w, h, 0, 0, c.width, c.height); return g.getImageData(0, 0, c.width, c.height); };
async function look(img, dx = 0, dy = 0) { const m = self.cv.matFromImageData(img); let r; try { [r] = await ocr.predict(m, PAGE); } finally { if (!m.isDeleted()) m.delete(); }   // a cv.Mat needs no page parts, so this works in a worker
  return r.items.filter(i => i.text.trim()).map(i => ({text: i.text.trim(), score: i.score, poly: i.poly.map(p => [p[0] + dx, p[1] + dy])})); }
async function read(bmp) {
  const W = bmp.width, H = bmp.height, one = new OffscreenCanvas(W, H); { const g = one.getContext("2d", {willReadFrequently: true}); g.fillStyle = "#fff"; g.fillRect(0, 0, W, H); g.drawImage(bmp, 0, 0); bmp.close(); bmp = one; }   // copied out of the graphics chip once: doing it per line took 0.4 s each
  let items = await look(data(bmp)), bent = false, src = bmp;
  if (L.uneven(items, W, H)) {
    const S = []; for (const x of [0, .29, .58]) for (const y of [0, .3, .6]) S.push(...await look(data(bmp, x * W, y * H, .42 * W, .4 * H), x * W, y * H));
    const f = L.bend(S, W, H);
    if (f) {
      const a = data(bmp), b = new ImageData(L.unbend(a.data, W, H, f), W, H), c = new OffscreenCanvas(W, H); c.getContext("2d", {willReadFrequently: true}).putImageData(b, 0, 0);
      const flat = await look(b); if (L.worth(flat) > L.worth(items)) { items = flat; bent = true; src = c; }
    }
  }
  // second look, larger, at anything unsure or holding a number, link or address: the two readings must agree
  const lines = items.map(L.box).map(l => { const t = L.latin(l.text); if (t !== l.text) { l.text = t; l.score = Math.min(l.score, .8); } return l; }).filter(l => /[A-Za-z0-9\u00c0-\u024f]/.test(l.text));   // logos and marks read as odd symbols are not words
  for (const l of lines) {
    l.ok = l.score >= .93; if (l.ok && !L.exact(l.text)) continue;
    const m = Math.round(l.h * .5), x = Math.max(0, l.x - m), y = Math.max(0, l.y - m), w = Math.min(W - x, l.w + 2 * m), h = Math.min(H - y, l.h + 2 * m);
    const again = (await look(data(src, x, y, w, h, Math.min(2, 1400 / w)))).map(L.box).filter(b => Math.abs(b.y + b.h / 2 - h * Math.min(2, 1400 / w) / 2) < h * Math.min(2, 1400 / w) * .3).sort((p, q) => p.x - q.x), t = L.latin(again.map(b => b.text).join(" ")), s = Math.min(...again.map(b => b.score), 1);
    if (!again.length) { l.ok = l.score >= .97; continue; }
    if (L.same(t, l.text)) { l.ok = true; if (s > l.score) { l.text = L.spaces(l.text, t); l.score = s; } }
    else { l.ok = false; l.other = t; if (s > l.score + .03 && L.near(t, l.text)) { l.other = l.text; l.text = t; l.score = s; } }
  }
  src.close?.(); return {w: W, h: H, lines, bent};
}
self.onmessage = async e => {
  const m = e.data; if (m.t !== "read") return; const t0 = performance.now();
  try { await load(); const r = await read(m.bmp); postMessage({t: "page", id: m.id, ...r, ms: Math.round(performance.now() - t0)}); }
  catch (x) { postMessage({t: "error", id: m.id, error: String(x?.message || x).slice(0, 200)}); }
  finally { m.bmp.close?.(); }
};
load().then(() => postMessage({t: "ready"}), x => postMessage({t: "error", error: String(x?.message || x).slice(0, 200)}));
