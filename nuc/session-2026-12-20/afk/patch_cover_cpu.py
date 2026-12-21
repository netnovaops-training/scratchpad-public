"""12-20 afk perf: sunCover / moonCover drew the swayed tree canvas into a tiny willReadFrequently canvas and read it
back (getImageData on a GPU canvas = a full GPU flush + readback, ~9 ms each, ~10/s in daytime). Now the tree layer's
alpha is kept on the CPU once (from the tile scan) and the cover is sampled from it, each point shifted by its tile's
current sway (S._dx), so the leaves still flicker across the sun. Same sample grids as before (sun 12x12 disc-weighted,
moon 8x8 even); 2x2 points per cell stand in for the old box downscale. Usage: patch_cover_cpu.py <living dir>"""
import sys, pathlib
p = pathlib.Path(sys.argv[1]) / "living-sky.js"
s = p.read_text(encoding="utf-8")
if "function coverAt(" in s: print("already", p); sys.exit()
PAIRS = [
    # keep the alpha + a tile index grid when the tiles are first scanned
    ("          if (on) t.push(x, y); }\n",
     "          if (on) t.push(x, y); }\n"
     "        const A = new Uint8Array(sw * sh); for (let i = 0; i < A.length; i++) A[i] = d[i * 4 + 3]; img._alpha = A;   // 12-20 for coverAt (no GPU readback)\n"),
    ("      img._tiles = t; }\n",
     "      img._tiles = t; const cols = Math.ceil(sw / TW), ti = new Int32Array(cols * Math.ceil(sh / TH)).fill(-1);\n"
     "      for (let i = 0; i < t.length; i += 2) ti[(t[i + 1] / TH) * cols + t[i] / TW] = i >> 1; img._ti = ti; img._cols = cols; }\n"),
    # sun: sample on the CPU
    ("""    if (!covC) { covC = off(); covC.width = covC.height = 12; }
    const c = covC.getContext("2d", { willReadFrequently: true }); c.clearRect(0, 0, 12, 12);
    try { c.drawImage(tr, sx - r, sy - r, 2 * r, 2 * r, 0, 0, 12, 12); } catch (e) { return cov; }
    const d = c.getImageData(0, 0, 12, 12).data; let s = 0, n = 0;
    for (let y = 0; y < 12; y++) for (let x = 0; x < 12; x++) { const q = Math.hypot(x - 5.5, y - 5.5) / 6; if (q > 1) continue;
      const wgt = 1 - .6 * q; s += d[(y * 12 + x) * 4 + 3] * wgt; n += wgt; }
    cov += (s / n / 255 - cov) * .6; sky.sunCover = cov; return cov;""",
     """    const v = coverAt(tr, sx, sy, r, 12, true); if (v == null) return cov;
    cov += (v - cov) * .6; sky.sunCover = cov; return cov;"""),
    ("""    if (!mcovC) { mcovC = off(); mcovC.width = mcovC.height = 8; }
    const c = mcovC.getContext("2d", { willReadFrequently: true }); c.clearRect(0, 0, 8, 8);
    try { c.drawImage(tr, sx - r, sy - r, 2 * r, 2 * r, 0, 0, 8, 8); } catch (e) { return; }
    const d = c.getImageData(0, 0, 8, 8).data; let s = 0; for (let i = 3; i < d.length; i += 4) s += d[i];
    mcov += (s / 64 / 255 - mcov) * .6; sky.moonCover = mcov;""",
     """    const v = coverAt(tr, sx, sy, r, 8, false); if (v == null) return;
    mcov += (v - mcov) * .6; sky.moonCover = mcov;"""),
    ("  let cov = 0, covT = 0, covC = null;\n",
     """  let cov = 0, covT = 0;
  // 12-20 perf: tree cover of a disc / square around (sx, sy) in the tree layer's own pixels, 0..1, read from the alpha
  // kept on the CPU; on the swayed canvas each point takes its tile's current shift. n x n cells, 2 x 2 points each;
  // disc = centre-weighted circle (sun), else an even square (moon). null = no alpha yet (image not scanned).
  function coverAt(tr, sx, sy, r, n, disc) {
    const img = tr && tr._src ? tr._src : tr; if (!img || !img.naturalWidth) return null;
    if (!img._alpha) { try { const c = off(); c.width = img.naturalWidth; c.height = img.naturalHeight; const g = c.getContext("2d", { willReadFrequently: true });
      g.drawImage(img, 0, 0); const d = g.getImageData(0, 0, c.width, c.height).data, a = new Uint8Array(c.width * c.height);
      for (let i = 0; i < a.length; i++) a[i] = d[i * 4 + 3]; img._alpha = a; } catch (e) { return null; } }   // calm: never tiled, scan once
    const A = img._alpha;
    const sw = img.naturalWidth, sh = img.naturalHeight, dx = tr._src ? tr._dx : null, ti = img._ti, cols = img._cols;
    let s = 0, wsum = 0;
    for (let y = 0; y < n; y++) for (let x = 0; x < n; x++) {
      let wgt = 1; if (disc) { const q = Math.hypot(x - (n - 1) / 2, y - (n - 1) / 2) / (n / 2); if (q > 1) continue; wgt = 1 - .6 * q; }
      let a = 0;
      for (let k = 0; k < 4; k++) {
        const px = Math.floor(sx - r + (x + .25 + .5 * (k & 1)) * 2 * r / n), py = Math.floor(sy - r + (y + .25 + .5 * (k >> 1)) * 2 * r / n);
        if (py < 0 || py >= sh || px < 0 || px >= sw) continue;
        const t = dx && ti ? ti[((py / TH) | 0) * cols + ((px / TW) | 0)] : -1, qx = px - (dx && t >= 0 ? dx[t] : 0);
        if (qx >= 0 && qx < sw) a += A[py * sw + qx];
      }
      s += a / 4 * wgt; wsum += wgt;
    }
    return wsum ? s / wsum / 255 : 0;
  }
"""),
]
for o, n in PAIRS:
    assert s.count(o) == 1, (p, o[:70], s.count(o)); s = s.replace(o, n)
assert s.count("let mcov = 0, mcovT = 0, mcovC = null;") == 1; s = s.replace("let mcov = 0, mcovT = 0, mcovC = null;", "let mcov = 0, mcovT = 0;")
with open(p, "r+", encoding="utf-8") as f: f.write(s); f.truncate()
print("patched", p)
