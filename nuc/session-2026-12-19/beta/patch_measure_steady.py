"""12-20 Measure each was noisy (+-2 ms from start-up work). Now: 8 s settle before the 6 s window, on/off measured
twice (alternating) and averaged; row names drop the "live since" tag. Usage: python3 patch_measure_steady.py <ivy-beta dir>"""
import sys, pathlib
B = pathlib.Path(sys.argv[1])
def patch(p, pairs):
    with open(p, "r+", encoding="utf-8") as f:
        s = f.read()
        for old, new in pairs:
            if new in s: continue
            assert s.count(old) == 1, (p.name, old[:70]); s = s.replace(old, new)
        f.seek(0); f.write(s); f.truncate()
    print("patched", p)
patch(B / "app" / "beta-mount.js", [("(last); }, 4000);", "(last); }, +(q.get(\"settle\") || 4000));")])
patch(B / "beta.js", [
    ('const name = v => { const b = boxes().find(x => x.value === v); return b ? b.parentElement.textContent.replace(/\\s+/g, " ").trim().split(/[:.(]/)[0].slice(0, 60) : v; };',
     'const name = v => { const b = boxes().find(x => x.value === v); if (!b) return v; const c = b.parentElement.cloneNode(true); c.querySelectorAll(".tag").forEach(t => t.remove());\n'
     '    return c.textContent.replace(/\\s+/g, " ").trim().split(/[:.(]/)[0].slice(0, 60); };'),
    ('      const demo = DEMO[v] || {}, on = await run(url(all(), demo)), offSet = all(); offSet.delete(v);\n      const off = await run(url(offSet, demo));',
     '      const demo = { ...(DEMO[v] || {}), settle: "8000" }, offSet = all(); offSet.delete(v);\n'
     '      const r = []; for (let k = 0; k < 2; k++) { r.push(await run(url(all(), demo)), await run(url(offSet, demo))); }   // on, off, on, off\n'
     '      const avg = (a, b) => ({ work: +((a.work + b.work) / 2).toFixed(2), fps: +((a.fps + b.fps) / 2).toFixed(1) }), on = avg(r[0], r[2]), off = avg(r[1], r[3]);'),
    ('(about 20 s each)', '(about 1 min each)'),
    ('"Done. Costs = script time with the line on minus with it off (small differences are noise)."',
     '"Done. Costs = script time with the line on minus with it off, two rounds averaged; under about 0.5 ms is noise."'),
])
