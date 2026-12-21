"""patch_sway.py - 12-18 Jason "they still need to move when the wind blows" + "All of them": the strip's trees,
Gemini tree tops and overhanging branches (sky-trees layer, a still 2D canvas) now sway like the photo's trees (shader).
Usage: py -3.12 -I patch_sway.py s-living-sky.js w-living-sky.js   (edits in place, once)"""
import sys
FN = r'''  // 12-18 Jason "they still need to move when the wind blows" / "All of them": the strip's trees, tree tops and
  // branches sway like the photo's (the shader's amplitude: 1.6 + 5.5W + 8W^2 px at 1536 wide, gust waves rolling
  // across). The layer is cut into 48 x 12 tiles (only tiles with leaves) that shift sideways by whole pixels at the
  // layer's own size (no seams from scaling); the phase runs slowly along x so neighbours differ by under a pixel.
  // Branches hang from the top edge: still at row 0, most at the tips; crowns move most at the top and match the
  // photo's top-row sway at the cut line. Reduced motion: the still layer.
  const TW = 48, TH = 12;
  function swayed(img, T) {
    if (calm || !ok(img)) return img;
    const sw = img.naturalWidth, sh = img.naturalHeight, bt0 = sh - (sc.sky_photo_rows || 80), ct = bt0 - 60;
    if (!img._tiles) { const t = [];
      try { const c = off(); c.width = sw; c.height = sh; const cx = c.getContext("2d"); cx.drawImage(img, 0, 0);
        const d = cx.getImageData(0, 0, sw, sh).data;
        for (let y = 0; y < sh; y += TH) for (let x = 0; x < sw; x += TW) { let on = false;
          for (let yy = y; yy < Math.min(sh, y + TH) && !on; yy += 2) for (let xx = x; xx < Math.min(sw, x + TW); xx += 3) if (d[(yy * sw + xx) * 4 + 3] > 8) { on = true; break; }
          if (on) t.push(x, y); }
      } catch (e) { for (let y = 0; y < sh; y += TH) for (let x = 0; x < sw; x += TW) t.push(x, y); }
      img._tiles = t; }
    const S = E[6] || (E[6] = off()); if (S.width !== sw || S.height !== sh) { S.width = sw; S.height = sh; }
    const s = S.getContext("2d"); s.globalCompositeOperation = "source-over"; s.clearRect(0, 0, sw, sh);
    const W = sky.wind, base = (TUNE.sway ?? 1) * (1.6 + 5.5 * W + 8 * W * W), t = img._tiles;
    for (let i = 0; i < t.length; i += 2) {
      const x = t[i], y = t[i + 1], yc = y + TH / 2, xu = (x + TW / 2) / sw;
      const f = yc < ct ? 2.2 * yc / ct : yc < bt0 ? 1.6 + .6 * (bt0 - yc) / 60 : 1.6;
      const gust = Math.pow(.5 + .5 * Math.sin(xu * 3.2 - yc / sh * .45 - T * (.5 + 1.6 * W)), 4) * (.25 + 1.6 * W);
      const ph = T * (1.1 + 1.6 * W) + xu * 2, fl = T * (3 + 4 * W) + xu * 3;
      const dx = Math.round(base * (1 + 1.4 * gust) * f * (Math.sin(ph) * .75 + Math.sin(fl) * .2));
      s.drawImage(img, x, y, TW, TH, x + dx, y, TW, TH);
    }
    return S;
  }
'''
for fn in sys.argv[1:]:
    s = open(fn, encoding="utf-8").read()
    assert "function swayed(" not in s, fn
    s = s.replace("  function drawBand(L, T) {", FN + "  function drawBand(L, T) {", 1)
    old = "    const tr = snowy ? tW : tS; if (ok(tr)) v.drawImage(tr, 0, 0, w, H);"
    new = "    const tr0 = snowy ? tW : tS, tr = ok(tr0) ? swayed(tr0, T) : null; if (tr) v.drawImage(tr, 0, 0, w, H);"
    assert old in s, fn; s = s.replace(old, new)
    old2 = "if (ok(tr)) ax.drawImage(tr, 0, 0, w, H);"
    assert old2 in s, fn; s = s.replace(old2, "if (tr) ax.drawImage(tr, 0, 0, w, H);")
    open(fn, "w", encoding="utf-8").write(s); print("patched", fn)
