"""12-20 perf, part 2 of the forced-layout clean-up (after patch_size_cache.py):
- living-lens.js: flare() and moonGlow() read stage + band getBoundingClientRect every frame; now the band's offset
  inside the stage is cached, refreshed when either changes size (ResizeObserver) and every 2 s as a safety net.
- living-sky.js: at night drawBand read getComputedStyle(body) --night every frame; living-sky.js sets it inline, so
  read body.style first (no style recalc), computed style only if it is not set inline.
Usage: patch_reads_cache.py <living dir> [...]   (in place)"""
import sys, pathlib
for d in sys.argv[1:]:
    p = pathlib.Path(d) / "living-lens.js"; s = p.read_text(encoding="utf-8")
    if "const bandAt =" not in s:
        a = "  new ResizeObserver(fit).observe(cv); fit();\n"; assert s.count(a) == 1, p
        s = s.replace(a, a + """  // 12-20 perf: the sky band's place in the stage, cached (was two getBoundingClientRect per effect per frame = forced layout)
  let BAND = null; const bandRO = new ResizeObserver(() => { BAND = null; }); bandRO.observe(stage); setInterval(() => { BAND = null; }, 2000);
  const bandAt = band => { if (!BAND || BAND.el !== band) { bandRO.observe(band); const sr = stage.getBoundingClientRect(), br = band.getBoundingClientRect();
    BAND = { el: band, left: br.left - sr.left, top: br.top - sr.top, width: br.width, height: br.height }; } return BAND; };
""", 1)
        o = "    const sr = stage.getBoundingClientRect(), br = band.getBoundingClientRect();\n"; assert s.count(o) == 2, (p, s.count(o))
        s = s.replace(o, "    const br = bandAt(band), sr = { left: 0, top: 0 };\n")
        with open(p, "r+", encoding="utf-8") as f: f.write(s); f.truncate(); print("patched", p)
    else: print("already", p)
    p = pathlib.Path(d) / "living-sky.js"; s = p.read_text(encoding="utf-8")
    o = 'parseFloat(getComputedStyle(body).getPropertyValue("--night")) || .42'
    if o in s:
        assert s.count(o) == 1, p
        s = s.replace(o, 'parseFloat(body.style.getPropertyValue("--night") || getComputedStyle(body).getPropertyValue("--night")) || .42')
        with open(p, "r+", encoding="utf-8") as f: f.write(s); f.truncate(); print("patched", p)
    else: print("already/absent", p)
