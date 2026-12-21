"""AFK 12-18 interface pass on live relax: buttons with no name, focus ring on Tab, colour pairs of remote / hints /
corner, overflow at 320 px and 200 % zoom (640 px), reduced motion (scene calm flag)."""
from playwright.sync_api import sync_playwright
JS_NAMES = """[...document.querySelectorAll('button, input, select, summary')].filter(e => e.offsetParent !== null).map(e => ({tag: e.tagName, id: e.id, name: (e.getAttribute('aria-label') || e.textContent || (e.labels && e.labels[0] && e.labels[0].textContent) || '').trim().slice(0, 30)})).filter(x => !x.name)"""
JS_COL = """(() => { const out = []; const lum = c => { const m = c.match(/[\\d.]+/g).map(Number); const f = v => { v /= 255; return v <= .03928 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4; }; return [.2126 * f(m[0]) + .7152 * f(m[1]) + .0722 * f(m[2]), m[3] ?? 1]; };
 for (const sel of ['#remote button', '#menuBtn', '#cond', '#clock', '#panel .hint', '#panel summary', '#panel button']) { const e = document.querySelector(sel); if (!e || e.offsetParent === null) continue; const cs = getComputedStyle(e);
  out.push({sel, color: cs.color, bg: cs.backgroundColor, opacity: cs.opacity, parentOpacity: getComputedStyle(e.parentElement).opacity, size: cs.fontSize}); } return out; })()"""
with sync_playwright() as pw:
    b = pw.chromium.launch(); pg = b.new_page(viewport={"width": 1440, "height": 900})
    pg.goto("https://relax.example.com/?v=a11y"); pg.wait_for_timeout(4000)
    print("no-name controls (closed):", pg.evaluate(JS_NAMES))
    pg.click("#start"); pg.wait_for_timeout(1500)
    for i in range(4):
        pg.keyboard.press("Tab"); pg.wait_for_timeout(150)
        print("tab", i, pg.evaluate("(() => { const e = document.activeElement, cs = getComputedStyle(e); return [e.id || e.textContent.trim().slice(0, 12), cs.outlineStyle, cs.outlineWidth, cs.outlineColor, cs.boxShadow.slice(0, 40)]; })()"))
    print("colours (awake):", pg.evaluate(JS_COL))
    pg.mouse.move(700, 400); pg.wait_for_timeout(5000)
    print("remote opacity idle:", pg.evaluate("getComputedStyle(document.querySelector('#remote')).opacity"))
    pg.click("#menuBtn"); pg.wait_for_timeout(500)
    print("no-name controls (menu):", pg.evaluate(JS_NAMES)); print("colours (menu):", pg.evaluate(JS_COL))
    for w in (320, 640):
        pg.set_viewport_size({"width": w, "height": 800}); pg.wait_for_timeout(600)
        print(w, "overflow x:", pg.evaluate("document.documentElement.scrollWidth - innerWidth"), "panel:", pg.evaluate("(() => { const r = document.querySelector('#panel').getBoundingClientRect(); return [Math.round(r.left), Math.round(r.right), Math.round(r.height), document.querySelector('#panel').scrollHeight]; })()"))
        pg.screenshot(path=f"a11y-{w}.png")
    b.close()
    b = pw.chromium.launch(); c = b.new_context(reduced_motion="reduce"); pg = c.new_page()
    pg.goto("https://relax.example.com/living.html?scene=ivy-pond&v=a11y"); pg.wait_for_timeout(8000)
    print("reduced motion calm:", pg.evaluate("window.living && window.living.calm"))
    b.close()
