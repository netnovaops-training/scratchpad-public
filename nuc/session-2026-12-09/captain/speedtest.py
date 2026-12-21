"""speedtest.py - Captain card speed test (2026-12-09, Jason: "Do a speed test before and after").
24 cards (the preview's 6 cards x4), Chromium, CPU slowed 4x, idle 5 s after 1.5 s settle.
Reports main-thread busy % (Performance TaskDuration / wall time) and frames per second, for a phone (412x823) and a
desktop (1366x900). Run: <venv python> speedtest.py captain-card.html [captain2.html ...] [--gate]
--gate (12-09): exit 1 if any page breaks the budget: phone idle main thread > 12%, any fps < 55, phone load > 400 ms.
Use it before a Captain change goes live: a slower card does not ship."""
import pathlib
import sys

from playwright.sync_api import sync_playwright

HERE = pathlib.Path(__file__).parent


def measure(page_file, w, h):
    src = (HERE / page_file).read_text(encoding="utf-8")
    a = src.index('<section class="cp-wrap')   # 12-09 v3: copy the whole section 4x (each copy = one row, so
    b = src.index("</section>") + len("</section>")   # v3's per-row content-visibility can skip rows off screen)
    tmp = HERE / f"_speed_{page_file}"
    tmp.write_text(src[:b] + src[a:b] * 3 + src[b:], encoding="utf-8")
    try:
        with sync_playwright() as pw:
            br = pw.chromium.launch()
            pg = br.new_page(viewport={"width": w, "height": h})
            cdp = pg.context.new_cdp_session(pg)
            cdp.send("Emulation.setCPUThrottlingRate", {"rate": 4})
            cdp.send("Performance.enable")
            errs = []
            pg.on("pageerror", lambda e: errs.append(str(e)))
            pg.goto(tmp.resolve().as_uri())
            pg.wait_for_timeout(1500)
            load = {x["name"]: x["value"] for x in cdp.send("Performance.getMetrics")["metrics"]}
            m0 = {x["name"]: x["value"] for x in cdp.send("Performance.getMetrics")["metrics"]}
            fps = pg.evaluate("""() => new Promise(r => { let n = 0; const t0 = performance.now();
                const f = () => { n++; if (performance.now() - t0 < 5000) requestAnimationFrame(f); else r(n / 5); };
                requestAnimationFrame(f); })""")
            m1 = {x["name"]: x["value"] for x in cdp.send("Performance.getMetrics")["metrics"]}
            br.close()
            measure.load_ms = round(load["TaskDuration"] * 1000)   # all main-thread work during load + 1.5 s settle
            return round((m1["TaskDuration"] - m0["TaskDuration"]) / 5 * 100), round(fps), errs
    finally:
        tmp.unlink()


BUDGET = {"phone_idle": 12, "fps": 55, "phone_load_ms": 400}
gate, failed = "--gate" in sys.argv, []
for f in [a for a in sys.argv[1:] if not a.startswith("--")]:
    for name, (w, h) in {"phone": (412, 823), "desktop": (1366, 900)}.items():
        busy, fps, errs = measure(f, w, h)
        print(f"{f:22} {name:8} load {measure.load_ms:5d} ms  idle main thread {busy:3d}%  {fps:3d} fps  errors {len(errs)}")
        if errs or fps < BUDGET["fps"] or (name == "phone" and (busy > BUDGET["phone_idle"] or measure.load_ms > BUDGET["phone_load_ms"])):
            failed.append(f"{f} {name}")
if gate:
    print("GATE " + ("FAILED: " + ", ".join(failed) if failed else f"passed (budget {BUDGET})"))
    sys.exit(1 if failed else 0)
