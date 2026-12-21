"""12-20 afk perf: the strip-tree sway drew ~1,570 tiles per band frame (47,000 drawImage/s, ~40% of the main thread
with their flush). Same motion, cheaper: (1) work out every tile's whole-pixel shift first; if none changed since the
last call, reuse the last picture; (2) neighbouring tiles in a row with the same shift are drawn as one strip.
Pixels match the old output except where two tiles' PAD overlap used to be drawn twice (semi-transparent edge pixels
are no longer doubled). Usage: python3 patch_sway_batch.py <living dir>   (in place, r+ / truncate)"""
import sys, pathlib
p = pathlib.Path(sys.argv[1]) / "living-sky.js"
OLD_HEAD = """    const S = E[6] || (E[6] = off()); if (S.width !== sw || S.height !== sh) { S.width = sw; S.height = sh; }
    const s = S.getContext("2d"); s.globalCompositeOperation = "source-over"; s.clearRect(0, 0, sw, sh);
    const W = sky.wind"""
NEW_HEAD = """    const S = E[6] || (E[6] = off()); let fresh = false; if (S.width !== sw || S.height !== sh) { S.width = sw; S.height = sh; fresh = true; }
    const W = sky.wind"""
OLD_TAIL = """      const dx = Math.round(base * (1 + .45 * gust) * f * ef * (Math.sin(ph) * .8 + Math.sin(fl) * .12));
      const x0 = Math.max(0, x - PAD), x1 = Math.min(sw, x + TW + PAD);
      s.drawImage(img, x0, y, x1 - x0, TH, x0 + dx, y, x1 - x0, TH);
    }
    return S;"""
NEW_TAIL = """      DX[i >> 1] = Math.round(base * (1 + .45 * gust) * f * ef * (Math.sin(ph) * .8 + Math.sin(fl) * .12));
    }
    // 12-20 perf: same picture as before, far fewer draws. Nothing moved by a whole pixel -> keep the last picture;
    // otherwise one drawImage per run of touching tiles in a row that share a shift (was one per tile, ~1,570).
    let same = !fresh && S._src === img && S._dx && S._dx.length === DX.length;
    for (let j = 0; same && j < DX.length; j++) if (S._dx[j] !== DX[j]) same = false;
    if (same) return S;
    S._src = img; S._dx = DX.slice();
    const s = S.getContext("2d"); s.globalCompositeOperation = "source-over"; s.clearRect(0, 0, sw, sh);
    for (let i = 0, n = t.length >> 1; i < n;) {
      const y = t[2 * i + 1], dx = DX[i], xs = t[2 * i]; let j = i + 1;
      while (j < n && t[2 * j + 1] === y && t[2 * j] === t[2 * j - 2] + TW && DX[j] === dx) j++;
      const x0 = Math.max(0, xs - PAD), x1 = Math.min(sw, t[2 * j - 2] + TW + PAD);
      s.drawImage(img, x0, y, x1 - x0, TH, x0 + dx, y, x1 - x0, TH); i = j;
    }
    return S;"""
s = p.read_text(encoding="utf-8")
if "12-20 perf: same picture" in s: print("already", p); sys.exit()
for o, n in ((OLD_HEAD, NEW_HEAD), (OLD_TAIL, NEW_TAIL)):
    assert s.count(o) == 1, (p, o[:60], s.count(o)); s = s.replace(o, n)
# the shift list, sized to the tile count (tiles never change after the first call per image)
s = s.replace("    const W = sky.wind, base = (TUNE.sway ?? 1)", "    const DX = img._dxBuf || (img._dxBuf = new Int16Array(img._tiles.length >> 1));\n    const W = sky.wind, base = (TUNE.sway ?? 1)", 1)
with open(p, "r+", encoding="utf-8") as f: f.write(s); f.truncate()
print("patched", p)
