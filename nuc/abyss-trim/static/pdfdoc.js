// Abyss PDF pages (2026-11-24, Jason: "add PDF.js viewing to Abyss now"). An ES module, imported on demand by
// view.js, aview.js (one-time and album viewers) and sview.js (shareable links); nothing loads until a PDF is opened.
//
// LIBRARY: PDF.js = pdfjs-dist 6.5.438 (Apache-2.0, npm 2026-11-01, 23 days old: the newest release, and it is
// past the 2-weeks-old rule). Vendored byte for byte from the npm tarball
// (integrity sha512-vg8Pw1x+...ddFxpA==): static/pdfjs.js = build/pdf.min.mjs, static/pdfworker.js =
// build/pdf.worker.min.mjs (sha256 of both checked by test_pdf.py), licence static/PDFJS-LICENSE.txt. Served by
// Abyss itself (/static/), never a CDN. The CSP is unchanged: the worker is same-origin, and worker-src falls back
// to script-src 'self' (checked in Chrome by test_pdf_pw.py: the worker starts, no CSP violation).
//
// RULES (checked by test_pdf_pw.py in real Chrome):
//  * Pages are drawn ONLY into a canvas the caller owns. No text layer and no annotation layer are ever made, so
//    there is no text to select or copy, no link or form to click; annotation appearances are painted flat into the
//    pixels (AnnotationMode.ENABLE). No <embed>, <iframe>, <object>, no PDF viewer UI, no print or download here.
//  * PDF JavaScript never runs: PDF.js runs document scripts only through its scripting sandbox (pdf.sandbox.mjs,
//    driven by the full viewer's PDFScriptingManager), which is NOT shipped and never loaded. XFA is off
//    (enableXfa false). 6.5.438 has no eval/new Function code path at all (grep of both files: no eval call; the
//    one "new Function" hit is the class name FunctionBasedShading); isEvalSupported is passed false anyway in case a future update brings
//    it back, and the CSP has no 'unsafe-eval'. Proved with a PDF whose OpenAction is JavaScript (alert, console,
//    submitForm): no dialog, no console line, no request.
//  * The caller has the decrypted bytes; a COPY goes to the PDF.js worker (it is transferred there, so the caller
//    can zero its own). destroy() ends the worker, which drops that copy.
//  * Lazy: one page is parsed and drawn when asked for (disableAutoFetch), so a large PDF (up to the usual 200 MB
//    cap) costs one page at a time. Canvas size is capped (MAX_SIDE, MAX_AREA) so a huge page can't run memory out.
//  * Not shipped (to keep it small and self-contained): standard_fonts, cmaps, wasm. Non-embedded standard fonts use
//    the system's fonts (useSystemFonts); a CJK PDF that relies on an unembedded CMap, or a JPEG 2000 image, may draw
//    without that text/image (PDF.js only warns). Password-protected PDFs: openPdf throws (the caller says so).
// Main-thread rendering (disableWorkerRendering): 6.x can also draw in a second "renderer" worker through an
// OffscreenCanvas; Abyss draws into its own canvas, so that second worker (and its script) is never needed.
const MAX_SIDE = 4096, MAX_AREA = 16777216;     // 4096 x 4096 pixels at most per page
let libP = null;

function lib() {
  return libP || (libP = import("/static/pdfjs.js").then(L => {
    L.GlobalWorkerOptions.workerSrc = "/static/pdfworker.js";     // a module worker from this origin
    return L;
  }));
}

// Open decrypted PDF bytes. Returns {pages, draw(n, maxW, maxH) -> canvas, destroy()}. Throws on a broken or
// password-protected PDF (and on a page count of 0).
export async function openPdf(bytes) {
  const L = await lib();
  const task = L.getDocument({
    data: new Uint8Array(bytes),             // a copy: PDF.js transfers it to the worker
    isEvalSupported: false, enableXfa: false, disableWorkerRendering: true,
    disableAutoFetch: true, disableStream: true, disableRange: true, useWasm: false,
    stopAtErrors: false, verbosity: 0,
  });
  let doc;
  try { doc = await task.promise; }
  catch (e) { try { await task.destroy(); } catch (e2) {} throw e; }
  if (!doc.numPages) { try { await task.destroy(); } catch (e) {} throw new Error("no pages"); }
  return {
    pages: doc.numPages,
    // Page n (1-based) drawn to fit maxW x maxH device pixels (enlarged to fit, as a PDF's 1x is only 72 dpi).
    async draw(n, maxW, maxH) {
      const page = await doc.getPage(n);
      try {
        const one = page.getViewport({scale: 1});
        let s = Math.min(maxW / one.width, maxH / one.height);
        s = Math.min(s, MAX_SIDE / Math.max(one.width, one.height), Math.sqrt(MAX_AREA / (one.width * one.height)));
        const vp = page.getViewport({scale: Math.max(s, 0.05)});
        const c = document.createElement("canvas");
        c.width = Math.max(1, Math.floor(vp.width)); c.height = Math.max(1, Math.floor(vp.height));
        const ctx = c.getContext("2d");
        ctx.fillStyle = "#fff"; ctx.fillRect(0, 0, c.width, c.height);
        await page.render({canvas: c, canvasContext: ctx, viewport: vp, annotationMode: L.AnnotationMode.ENABLE}).promise;
        return c;
      } finally { try { page.cleanup(); } catch (e) {} }
    },
    async destroy() { try { await task.destroy(); } catch (e) {} },
  };
}
