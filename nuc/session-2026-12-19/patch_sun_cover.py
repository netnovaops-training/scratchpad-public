"""12-19 Jason: "include the foreground trees affecting the sunlight exposure".
Samples the swayed strip trees' alpha over the sun disc ~11x/s; the photo's sun glare (halo, rays, streak, ghosts)
dims by up to 85% and flickers as the leaves move. Exposes sky.sunCover (0..1, read-only) for add-ons.
Usage: python3 patch_sun_cover.py <living-sky.js> [...]   (skips a file already patched)"""
import sys

HELPER_AT = "  // 12-18 sun and moon on the strip:"
HELPER = '''  // 12-19 Jason "foreground trees affecting the sunlight": how much of the sun disc the swayed strip trees cover
  // right now (alpha over 1.5x the disc, centre-weighted, ~11 checks/s, eased) -> the glare on the photo dims and
  // flickers as the leaves move. sky.sunCover is read-only for add-ons. Reduced motion: the still layer, no flicker.
  let cov = 0, covT = 0, covC = null;
  function sunCover(tr, L, H) {
    if (!tr || L.SB[2] < .02) { cov *= .85; sky.sunCover = cov; return cov; }
    const now = performance.now(); if (now - covT < 90) return cov; covT = now;
    const tw = tr.width || tr.naturalWidth, th = tr.height || tr.naturalHeight, k = th / H;
    const r = Math.max(3, .042 * sc.h / ROWS() * H * grow(L.s.alt) * k), sx = L.SB[0] * tw, sy = bandF(L.s.alt) * th;
    if (!covC) { covC = off(); covC.width = covC.height = 12; }
    const c = covC.getContext("2d", { willReadFrequently: true }); c.clearRect(0, 0, 12, 12);
    try { c.drawImage(tr, sx - r, sy - r, 2 * r, 2 * r, 0, 0, 12, 12); } catch (e) { return cov; }
    const d = c.getImageData(0, 0, 12, 12).data; let s = 0, n = 0;
    for (let y = 0; y < 12; y++) for (let x = 0; x < 12; x++) { const q = Math.hypot(x - 5.5, y - 5.5) / 6; if (q > 1) continue;
      const wgt = 1 - .6 * q; s += d[(y * 12 + x) * 4 + 3] * wgt; n += wgt; }
    cov += (s / n / 255 - cov) * .6; sky.sunCover = cov; return cov;
  }
'''
CALL_OLD = "const tr0 = snowy ? tW() : tS, tr = ok(tr0) ? swayed(tr0, T) : null; if (tr) v.drawImage(tr, 0, 0, w, H);"
CALL_NEW = CALL_OLD + " sunCover(tr, L, H);"
SB_OLD = "gl.uniform4fv(U.SB, band ? [L.SB[0], photoY(L.s.alt), L.SB[2], L.SB[3]] : L.SB);"
SB_NEW = "gl.uniform4fv(U.SB, band ? [L.SB[0], photoY(L.s.alt), L.SB[2] * (1 - .85 * cov), L.SB[3]] : L.SB);"

for p in sys.argv[1:]:
    s = open(p, encoding="utf-8").read()
    if "function sunCover(" in s:
        print("skip (patched)", p); continue
    for old in (HELPER_AT, CALL_OLD, SB_OLD):
        assert s.count(old) == 1, (p, old[:40], s.count(old))
    s = s.replace(HELPER_AT, HELPER + HELPER_AT).replace(CALL_OLD, CALL_NEW).replace(SB_OLD, SB_NEW)
    with open(p, "r+", encoding="utf-8") as f:
        f.write(s); f.truncate()
    print("patched", p)
