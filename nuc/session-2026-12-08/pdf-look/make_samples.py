"""make_samples.py - 2026-12-08 SAMPLE run for Jason: "Give me a sample of what a finished PDF looks like first. Using the
Pi to make it. I want [it] to look like it does as a ticket, both finished and pending, and open."
How: Playwright (PC) opens the REAL ticket page through the tunnel, opens every section, drops the share-private parts
(Ask Hermes, "Your note" log lines, the note box, Ticket file for AI, every button/input), inlines CSS + images into one
self-contained HTML file. The Pi's Gotenberg (Chromium, 127.0.0.1:3005 on the Pi) prints it to A4 PDF with backgrounds.
Nothing is changed on the server; samples only.
Needs: ssh -N -L 18788:127.0.0.1:8788 server@100.64.0.10 and env TICKETS_OWNER (never printed).
    py -3.14 make_samples.py OUTDIR 1169 1060 1117
OUTCOME 2026-12-08: see README.md next to this file."""
import os
import pathlib
import subprocess
import sys

from playwright.sync_api import sync_playwright

BASE, OUT = "http://127.0.0.1:18788/", pathlib.Path(sys.argv[1])
IDS = sys.argv[2:]
PI = ["ssh", "-p", "1143", "jason@100.64.0.11"]

SNAP = r"""async () => {
  const tk = document.querySelector("#tk");
  // open everything: sections, the six-badge list, "Show more" peeks; show the screenshots panel after the ticket
  tk.querySelectorAll(".sec").forEach(s => { s.classList.add("open"); const sb = s.querySelector(".sb"); if (sb) sb.inert = false; });
  tk.querySelectorAll(".peek").forEach(p => p.classList.add("full"));
  const rm = tk.querySelector(".rmore"); if (rm && rm.getAttribute("aria-expanded") !== "true") rm.click();
  const ts = tk.querySelector("#tp-s"); if (ts && ts.querySelector("img")) ts.hidden = false; else if (ts) ts.remove();
  // share copy: no Hermes Q&A, no Jason notes, no AI file, nothing clickable
  tk.querySelector("#note")?.parentElement?.remove();   // the note box + its kind chips (before textareas go)
  tk.querySelectorAll("[data-nk],[data-note]").forEach(e => e.remove());
  tk.querySelectorAll('[data-sec="ask"],[data-sec="ai"],.bar-top,.ttabs,textarea,input,select,.peekb,.rmore,.btools').forEach(e => e.remove());
  tk.querySelectorAll(".log li").forEach(li => { if (["Your note", "Ask", "Hermes", "Prev"].includes(li.querySelector("b")?.textContent?.trim())) li.remove(); });
  tk.querySelectorAll("a,button,span").forEach(a => { if (/^Open ticket$/i.test(a.textContent.trim())) a.remove(); });   // dead in a PDF
  tk.querySelector("#note")?.parentElement?.remove();
  tk.querySelectorAll("button").forEach(b => { const s = document.createElement("span"); s.className = b.className; s.innerHTML = b.innerHTML; b.replaceWith(s); });
  // inline images (img src + background-image) as data URLs
  const toData = async u => { try { const r = await fetch(u, {credentials:"same-origin"}); const b = await r.blob();
      return await new Promise(ok => { const f = new FileReader(); f.onload = () => ok(f.result); f.readAsDataURL(b); }); } catch { return u; } };
  for (const im of tk.querySelectorAll("img")) if (im.src && !im.src.startsWith("data:")) im.src = await toData(im.src);
  for (const el of tk.querySelectorAll("[style*='url(']")) { const m = el.style.backgroundImage.match(/url\("?([^")]+)"?\)/);
    if (m && !m[1].startsWith("data:")) el.style.backgroundImage = `url(${await toData(m[1])})`; }
  // CSS: same-origin sheets inlined; font links kept (the Pi fetches Google Fonts)
  let css = ""; for (const s of document.styleSheets) { try { for (const r of s.cssRules) css += r.cssText + "\n"; } catch {} }
  const fonts = [...document.querySelectorAll('link[rel="stylesheet"][href*="fonts.googleapis"]')].map(l => l.outerHTML).join("");
  const cls = document.documentElement.className;
  return `<!doctype html><html lang="en" class="${cls}"><head><meta charset="utf-8"><title>${document.querySelector("#tk-title")?.textContent || "Ticket"}</title>${fonts}
<style>${css}
@page{size:A4;margin:10mm 0;background:${getComputedStyle(document.body).backgroundColor}}
html,body{background:${getComputedStyle(document.body).backgroundColor}!important}
body{-webkit-print-color-adjust:exact;print-color-adjust:exact}
#tk{display:block!important}
.six li,.log li,.kv>*,.sec h2,.big-prog,.under{break-inside:avoid}
.sec h2{break-after:avoid}
.peek{max-height:none!important;-webkit-mask:none!important;mask:none!important}
.peek::after{display:none!important}
.pdf-foot{margin:24px 0 0;font-size:.8rem;color:var(--ink2);text-align:center}
</style></head><body>${tk.outerHTML}<p class="pdf-foot">Ticket No. ${location.hash.split("/")[1]} &middot; shared copy, made ${new Date().toLocaleDateString(undefined,{year:"numeric",month:"short",day:"numeric"})} &middot; notes and Hermes answers left out</p></body></html>`;
}"""

OUT.mkdir(parents=True, exist_ok=True)
with sync_playwright() as p:
    b = p.chromium.launch()
    ctx = b.new_context(viewport={"width": 794, "height": 1123}, bypass_csp=True,
                        extra_http_headers={"X-Auth-Email": os.environ["TICKETS_OWNER"]})
    pg = ctx.new_page()
    for tid in IDS:
        pg.goto(f"{BASE}#t/{tid}", wait_until="networkidle")
        pg.wait_for_selector("#tk-title")
        pg.wait_for_timeout(800)
        html = pg.evaluate(SNAP)
        h = OUT / f"ticket-{tid}.html"
        h.write_text(html, encoding="utf-8")
        # Pi: Gotenberg Chromium -> PDF (screen media keeps the app look; backgrounds on; A4)
        pdf = subprocess.run(PI + ["curl -sS --fail -X POST http://127.0.0.1:3005/forms/chromium/convert/html "
                                   "-F files=@/dev/stdin\\;filename=index.html -F printBackground=true "
                                   "-F emulatedMediaType=screen -F preferCssPageSize=true -F waitDelay=2s"],
                             input=html.encode(), capture_output=True, timeout=180)
        ok = pdf.returncode == 0 and pdf.stdout.startswith(b"%PDF")
        if ok:
            (OUT / f"ticket-{tid}.pdf").write_bytes(pdf.stdout)
        print(tid, "PDF" if ok else f"FAILED {pdf.stderr.decode(errors='replace')[-200:]}", len(pdf.stdout))
    b.close()
