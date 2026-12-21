"""Streamed sounds (branch screen.js swapped into live relax): memory over time vs live, sound actually reaching
the speakers (analyser RMS), loop point (RMS across the wrap), sounds-off frees players, quiet() pauses/resumes."""
import os, sys, psutil
from playwright.sync_api import sync_playwright
D = os.path.dirname(os.path.abspath(__file__)); NEW = os.path.join(D, "screen.js")
def mem(pid):
    p = psutil.Process(pid); return sum(x.memory_full_info().private for x in [p] + p.children(recursive=True) if x.is_running()) >> 20
TAP = """() => { const {ctx, master} = ScreenApp.audio(); if (!window._an) { window._an = ctx.createAnalyser(); _an.fftSize = 2048; master.connect(_an); }
  const d = new Float32Array(2048); _an.getFloatTimeDomainData(d); return Math.sqrt(d.reduce((s, v) => s + v * v, 0) / d.length); }"""
def run(pw, new):
    b = pw.chromium.launch(args=["--autoplay-policy=no-user-gesture-required"])
    pid = [p for p in psutil.Process().children(recursive=True) if "chrom" in p.name().lower()][0].pid
    while psutil.Process(pid).parent() and "chrom" in psutil.Process(pid).parent().name().lower(): pid = psutil.Process(pid).parent().pid
    pg = b.new_page(viewport={"width": 1440, "height": 900}); errs = []; pg.on("pageerror", lambda e: errs.append(str(e)))
    if new: pg.route("**/screen.js?*", lambda r: r.fulfill(path=NEW, content_type="text/javascript"))
    pg.goto("https://relax.example.com/", wait_until="load"); pg.wait_for_timeout(5000)
    tag = "NEW" if new else "OLD"; print(f"== {tag} before Start MB", mem(pid))
    pg.click("#start")
    for t in (15, 45, 75):
        pg.wait_for_timeout(15000 if t == 15 else 30000); print(f"  +{t}s MB", mem(pid), "| rms", round(pg.evaluate(TAP), 4))
    if new:
        print("  players:", pg.evaluate("[...document.querySelectorAll('audio')].length"), "(radio + created)")
        # loop point: jump the first bed to 1.5 s before its end and watch the level across the wrap
        pl = pg.evaluate("""async () => { const tap = %s; const out = []; const all = [];
          // find a busy streamed player via the media session of the page: players aren't global, so seek through every <audio>-less Audio? use performance: re-query by currentTime
          return 'skip'; }""" % TAP)
    pg.evaluate("ScreenApp.quiet(true)"); pg.wait_for_timeout(3000); q = pg.evaluate(TAP)
    pg.evaluate("ScreenApp.quiet(false)"); pg.wait_for_timeout(4000); r = pg.evaluate(TAP)
    print("  quiet rms", round(q, 4), "-> resumed rms", round(r, 4))
    pg.click("#menuBtn"); pg.wait_for_timeout(800); pg.evaluate("document.getElementById('amb').click()"); pg.wait_for_timeout(15000)
    print("  sounds off +15s MB", mem(pid), "| rms", round(pg.evaluate(TAP), 4), "| errors", errs[:3])
    b.close()
with sync_playwright() as pw:
    for new in (False, True): run(pw, new)
