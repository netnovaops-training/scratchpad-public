"""living-clouds.js: load cloud pictures only when a cloud needs one (was: all 10 at start), and bring the sunset
cloud back at morning/evening (sunset-2 only: sunset-1 has the sky baked in, needs a new cut-out).
Usage: python3 patch_clouds_lazy.py <path/to/living-clouds.js>"""
import sys
p = sys.argv[1]; s = open(p).read()
def rep(a, b):
    global s
    assert s.count(a) == 1, ("not found once", a[:60]); s = s.replace(a, b)
rep('''stratocumulus: ["stratocumulus-1"], sunset: ["sunset-1", "sunset-2"] };''',
    '''stratocumulus: ["stratocumulus-1"], sunset: ["sunset-2"] };   // 12-20 sunset-1 left out: sky baked into the cut-out (box edge)''')
rep('''  const img = {};
  for (const list of Object.values(FILES)) for (const f of list) { const i = new Image(); i.src = `${LV.engine}clouds/${f}.webp`; img[f] = i; }''',
    '''  // 12-20 lazy: a picture is fetched the first time a cloud uses it (was all 10 at start; 2-4 are on screen at a time)
  const img = {};
  const pic = f => img[f] || (img[f] = Object.assign(new Image(), { decoding: "async", src: `${LV.engine}clouds/${f}.webp` }));''')
rep('''        const g = grp;   // 12-17: sunset photos showed square edges; sky.js now warms every cloud at a low sun instead''',
    '''        // 12-20 Jason wants the sunset clouds: at morning/evening the first near/mid cumulus is the sunset one
        const g = warm && i === 0 && (grp === "cumulus-near" || grp === "cumulus-mid") ? "sunset" : grp;''')
rep('''        out.push({ f: files[Math.floor(R(0, files.length))], dist,''',
    '''        const f = files[Math.floor(R(0, files.length))]; pic(f);
        out.push({ f, dist,''')
rep('''      c.a += (c.to - c.a) * (1 - Math.exp(-dt / 5));
      c.x += c.v * wind * dt / 1536;                                       // scene px per second -> 0..1
      const im = img[c.f]; if (!im.complete || !im.naturalWidth) continue;''',
    '''      const im = img[c.f]; if (!im.complete || !im.naturalWidth) continue;   // 12-20 still loading: wait, then fade in from 0
      c.a += (c.to - c.a) * (1 - Math.exp(-dt / 5));
      c.x += c.v * wind * dt / 1536;                                       // scene px per second -> 0..1''')
open(p, "w").write(s); print("patched", p)
