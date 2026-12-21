"""probe.py - signed-in rendered checks of /tickets for the better-interface review (2026-12-09).
Shots: list + one ticket at 320/390/1366, dark + light. Checks: unnamed controls, focus ring on Tab,
contrast of visible text, horizontal overflow at 320, reduced-motion animations still running."""
import json, os, sys
sys.path.insert(0, "D:/scratchpad/tools")
from playwright.sync_api import sync_playwright
from ticket_shot import sign_in

OUT = "C:/tmp/tix/shots-" + sys.argv[2]
os.makedirs(OUT, exist_ok=True)
URL = sys.argv[1]

CHECK_JS = r"""() => {
 const vis = e => { const r = e.getBoundingClientRect(), s = getComputedStyle(e);
   return r.width > 0 && r.height > 0 && s.visibility !== 'hidden' && s.display !== 'none'; };
 const nameOf = e => (e.getAttribute('aria-label') || e.getAttribute('title') ||
   (e.getAttribute('aria-labelledby') && document.getElementById(e.getAttribute('aria-labelledby'))?.textContent) ||
   e.textContent || e.value || e.getAttribute('alt') || (e.labels && e.labels[0]?.textContent) || '').trim();
 const ctl = [...document.querySelectorAll('a[href],button,input,select,textarea,[role=button],[tabindex]:not([tabindex="-1"])')].filter(vis);
 const unnamed = ctl.filter(e => !nameOf(e) && !e.querySelector('img[alt]:not([alt=""]),svg title'))
   .map(e => e.outerHTML.slice(0, 160));
 const lum = c => { const m = c.match(/[\d.]+/g); if (!m) return null; const [r,g,b] = m.slice(0,3).map(v => { v/=255; return v<=.03928? v/12.92 : ((v+.055)/1.055)**2.4; }); return {L: .2126*r+.7152*g+.0722*b, a: m[3] === undefined ? 1 : +m[3]}; };
 const bgOf = e => { while (e) { const c = getComputedStyle(e).backgroundColor; const l = lum(c); if (l && l.a > .5) return l.L; e = e.parentElement; } return lum(getComputedStyle(document.body).backgroundColor)?.L ?? 1; };
 const low = [];
 for (const e of document.querySelectorAll('body *')) {
   if (!vis(e) || ![...e.childNodes].some(n => n.nodeType === 3 && n.textContent.trim())) continue;
   const s = getComputedStyle(e), f = lum(s.color); if (!f || f.a < .5) continue;
   const b = bgOf(e), hi = Math.max(f.L, b), lo = Math.min(f.L, b), ratio = (hi+.05)/(lo+.05);
   const big = parseFloat(s.fontSize) >= 24 || (parseFloat(s.fontSize) >= 18.66 && +s.fontWeight >= 700);
   if (ratio < (big ? 3 : 4.5)) low.push({t: e.textContent.trim().slice(0, 40), cls: e.className?.toString().slice(0,40), ratio: +ratio.toFixed(2), fs: s.fontSize});
 }
 const anims = document.getAnimations().filter(a => a.playState === 'running').length;
 return {controls: ctl.length, unnamed: unnamed.slice(0, 15), unnamedCount: unnamed.length,
   lowContrast: low.slice(0, 25), lowCount: low.length, overflowX: document.documentElement.scrollWidth - innerWidth,
   runningAnims: anims, tinyText: [...document.querySelectorAll('body *')].filter(e => vis(e) && e.childNodes[0]?.nodeType===3 && e.textContent.trim() && parseFloat(getComputedStyle(e).fontSize) < 12).length};
}"""

FOCUS_JS = r"""() => { const e = document.activeElement; if (!e || e === document.body) return null;
 const s = getComputedStyle(e);
 return {tag: e.tagName, cls: e.className?.toString().slice(0,40), txt: (e.textContent||'').trim().slice(0,30),
   outline: s.outlineStyle !== 'none' && parseFloat(s.outlineWidth) > 0, shadow: s.boxShadow !== 'none'}; }"""


def main():
    res = {}
    with sync_playwright() as p:
        b = p.chromium.launch()
        ctx = b.new_context(viewport={"width": 1366, "height": 900})
        pg = ctx.new_page()
        if not sign_in(pg):
            print("SIGN-IN FAILED"); return
        state = ctx.storage_state()
        for scheme in ("dark", "light"):
            for w in (320, 390, 1366):
                c = b.new_context(viewport={"width": w, "height": 900}, color_scheme=scheme, storage_state=state,
                                  reduced_motion="reduce" if w == 390 else "no-preference")
                q = c.new_page(); errs = []
                q.on("pageerror", lambda e: errs.append(str(e)[:200]))
                q.goto(URL); q.wait_for_timeout(3500)
                k = f"{scheme}-{w}"
                q.screenshot(path=f"{OUT}/list-{k}.png", full_page=False)
                r = q.evaluate(CHECK_JS); r["errors"] = errs
                if w == 1366 and scheme == "dark":
                    foc = []
                    for _ in range(25):
                        q.keyboard.press("Tab"); foc.append(q.evaluate(FOCUS_JS))
                    r["focus"] = foc
                # open first ticket
                link = q.locator("a[href*='#t/'], [data-id]").first
                try:
                    link.click(timeout=3000); q.wait_for_timeout(2500)
                    q.screenshot(path=f"{OUT}/ticket-{k}.png", full_page=False)
                    r["ticket"] = q.evaluate(CHECK_JS); r["ticket_url"] = q.url
                except Exception as e:
                    r["ticket"] = f"open failed: {e}"[:200]
                res[k] = r
                c.close()
        b.close()
    open(f"C:/tmp/tix/probe-{sys.argv[2]}.json", "w").write(json.dumps(res, indent=1))
    for k, r in res.items():
        t = r.get("ticket") if isinstance(r.get("ticket"), dict) else {}
        print(k, "ctl", r["controls"], "unnamed", r["unnamedCount"], "lowC", r["lowCount"], "ovX", r["overflowX"],
              "anims", r["runningAnims"], "tiny", r["tinyText"], "err", len(r["errors"]),
              "| ticket unnamed", t.get("unnamedCount"), "lowC", t.get("lowCount"), "ovX", t.get("overflowX"))


main()
