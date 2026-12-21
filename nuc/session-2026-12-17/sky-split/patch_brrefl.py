"""patch_brrefl.py - 12-18 Jason "If the trees in the foreground cast reflection add that too": the overhanging
branches (the swaying tree layer, strip rows 0..205 only; below that are the far trees, whose reflection is baked in)
mirrored into the nearer half of the open water (photo rows ~411..616), as a dark rippling silhouette, on water only.
Canvas .skyw sits in .pic just above the picture (.gll), so the page tints still fall on it.
Usage: py -3.12 -I patch_brrefl.py   (edits s-/w- living.js, living-sky.js, living.css in place, once)"""
JS = ('      pic.style.height = (100 / (1 + ex)).toFixed(3) + "%";',
      '''      if (sc.water && sc.sky_trees) {   // 12-18 the overhanging branches' reflection in the near water (drawn by living-sky.js)
        const cw = document.createElement("canvas"); cw.className = "skyw"; cw.setAttribute("aria-hidden", "true"); pic.querySelector(".gll").after(cw);
      }
      pic.style.height = (100 / (1 + ex)).toFixed(3) + "%";''')
SKY_TOP = ('  const bandImg = n => { if (!n) return null; const i = new Image(); i.src = n; return i; };',
           '''  const bandImg = n => { if (!n) return null; const i = new Image(); i.src = n; return i; };
  const skyw = stage && stage.querySelector(".skyw"), wcx = skyw && skyw.getContext("2d"), wMask = skyw ? bandImg(sc.water) : null;
  // 12-18 Jason "If the trees in the foreground cast reflection add that too": the overhanging branches (tree layer rows
  // 0..BR_ROWS; below that are the far trees, whose reflection is baked into the picture) mirrored into the nearer open
  // water: branch bottom at photo row REF_TOP, rows go down from there (a branch overhead shows nearer to you). A dark
  // see-through silhouette (leaves block the bright sky's reflection), rippled in thin rows, on water only.
  const BR_ROWS = 205, REF_TOP = 411, REF_A = .38;
  function branchReflect(tr, T) {
    if (!wcx || !tr || !ok(wMask)) return;
    const k = Math.min(LV.dpr || 1.5, devicePixelRatio || 1) * .75, pw = Math.max(2, Math.round(skyw.clientWidth * k)), ph = Math.max(2, Math.round(skyw.clientHeight * k));
    if (skyw.width !== pw || skyw.height !== ph) { skyw.width = pw; skyw.height = ph; }
    const sw = tr.width || tr.naturalWidth, sh = tr.height || tr.naturalHeight, hy = ph / sc.h, br = BR_ROWS * sh / (256 + (sc.sky_photo_rows || 80));
    const c = wcx; c.globalCompositeOperation = "source-over"; c.clearRect(0, 0, pw, ph);
    const W = calm ? 0 : sky.wind, step = 3;
    for (let r = 0; r < br; r += step) {                     // source row r lands at REF_TOP + (br - r) photo rows, flipped
      const y = (REF_TOP + (br - r - step) / br * BR_ROWS) * hy, dx = (Math.sin(r * .21 + T * (1.3 + 2 * W)) * (1.2 + 4 * W) + Math.sin(r * .07 - T * .8) * 1.5) * pw / 1536;
      c.save(); c.translate(dx, y + step / br * BR_ROWS * hy); c.scale(1, -1);
      c.drawImage(tr, 0, r, sw, step, 0, 0, pw, step / br * BR_ROWS * hy); c.restore();
    }
    c.globalCompositeOperation = "source-in"; c.fillStyle = `rgba(14,22,16,${REF_A})`; c.fillRect(0, 0, pw, ph);
    c.globalCompositeOperation = "destination-in"; c.drawImage(wMask, 0, 0, pw, ph); c.globalCompositeOperation = "source-over";
  }''')
SKY_CALL = ('    const tr0 = snowy ? tW : tS, tr = ok(tr0) ? swayed(tr0, T) : null; if (tr) v.drawImage(tr, 0, 0, w, H);',
            '    const tr0 = snowy ? tW : tS, tr = ok(tr0) ? swayed(tr0, T) : null; if (tr) v.drawImage(tr, 0, 0, w, H);\n    branchReflect(tr, T);')
CSS = ('.stage .skyp { bottom: auto; pointer-events: none }', '.stage .skyp { bottom: auto; pointer-events: none }\n.stage .skyw { pointer-events: none }   /* 12-18 the overhanging branches\' reflection (living-sky.js) */')
for pre in ("s-", "w-"):
    for fn, (a, b) in ((pre + "living.js", JS), (pre + "living-sky.js", SKY_TOP), (pre + "living-sky.js", SKY_CALL), (pre + "living.css", CSS)):
        s = open(fn, encoding="utf-8").read(); assert s.count(a) == 1, (fn, a[:40]); open(fn, "w", encoding="utf-8").write(s.replace(a, b))
print("ok")
