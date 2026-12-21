"""12-19 Jason: "let the hanging fruit fall and other hanging things fall in storms and heavy wind at random" + "give
them filters of different levels of ripeness". Patches addons/hang/addon.js + addon.css in one add-on dir.
Usage: python3 patch_hang_fall_ripe.py <addons/hang dir>"""
import sys

d = sys.argv[1].rstrip("/") + "/"
p = d + "addon.js"
s = open(p, encoding="utf-8").read()
if "function storm(" in s:
    sys.exit("already patched")


def rep(old, new):
    global s
    assert s.count(old) == 1, old[:80]
    s = s.replace(old, new)


# 1. tag each item with its kind; fruit gets a ripeness
rep('        const im = sprite(it.file, "hang-item"), s2 = im.style;\n',
    '        const im = sprite(it.file, "hang-item"), s2 = im.style;\n'
    '        im._kind = i === hiveI ? "hive" : xmas ? "bulb" : fruity || BERRY.has(c.species) ? "fruit" : "seed";\n'
    '        if (im._kind === "fruit") ripen(im);\n')
# 1b. ?fruit=1 test switch
rep('Math.random() < (cfg.fruitChance ?? .5);', '(q.get("fruit") === "1" || Math.random() < (cfg.fruitChance ?? .5));   // ?fruit=1: every plain branch carries fruit (checks)')
# 2. start the storm watcher once the branches are placed
rep('    light(stage, fx, box);\n    far(stage, box, cfg);\n',
    '    light(stage, fx, box);\n    far(stage, box, cfg);\n    storm(stage, box);\n')

RIPE = r'''
  // 12-19 Jason "give them filters of different levels of ripeness": every fruit cluster gets a ripeness at random,
  // weighted by the month. Only the fruit's own pixels (reds, oranges, yellows, purples) are recoloured; leaves and
  // stems keep their green. 0 green, 1 turning, 2 ripe (the picture as is), 3 over-ripe (darker, browner).
  // ?ripe=0..1 sets every fruit (checks).
  const BERRY = new Set(["dogwood", "holly"]);
  const RIPE_M = [.75, .7, .6, .45, .35, .3, .35, .55, .7, .75, .75, .75];   // mean ripeness, Jan..Dec
  function ripeness() { const q = new URLSearchParams(location.search).get("ripe"); if (q != null && q !== "" && isFinite(+q)) return +q;
    return Math.max(0, Math.min(1, RIPE_M[new Date().getMonth()] + (Math.random() - .5) * .7)); }
  function ripen(im) {
    const r = ripeness(), lv = r < .3 ? 0 : r < .55 ? 1 : r < .85 ? 2 : 3; im._r = r; if (lv === 2) return;
    const go = () => { const w = im.naturalWidth, h = im.naturalHeight; if (!w || !im.parentNode) return;
      const cv = document.createElement("canvas"); cv.width = w; cv.height = h; const x = cv.getContext("2d", { willReadFrequently: true });
      x.drawImage(im, 0, 0); let d; try { d = x.getImageData(0, 0, w, h); } catch (e) { return; }
      const p = d.data, k0 = lv === 0 ? .85 : lv === 1 ? .45 : .9;
      for (let i = 0; i < p.length; i += 4) {
        if (p[i + 3] < 8) continue;
        const R = p[i], G = p[i + 1], B = p[i + 2], mx = Math.max(R, G, B), mn = Math.min(R, G, B), c = mx - mn, sat = mx ? c / mx : 0;
        if (sat < .22) continue;
        let hu = mx === R ? (G - B) / c * 60 : mx === G ? (2 + (B - R) / c) * 60 : (4 + (R - G) / c) * 60; if (hu < 0) hu += 360;
        if (hu > 68 && hu < 200) continue;                    // leaves and stems stay as they are
        const k = k0 * Math.min(1, (sat - .22) / .2);         // soft edge between the fruit and the rest
        if (lv < 2) { const Y = R * .3 + G * .59 + B * .11;   // unripe green, keeping the fruit's own light and shade
          p[i] = R + (Y * .55 + 52 - R) * k; p[i + 1] = G + (Y * .7 + 88 - G) * k; p[i + 2] = B + (Y * .3 + 22 - B) * k; }   // pale green even for dark fruit (tuned on ripe_sheet.py)
        else { const Y = R * .3 + G * .59 + B * .11; p[i] = (R * .75 + Y * .25) * (1 - .32 * k); p[i + 1] = (G * .75 + Y * .25) * (1 - .5 * k); p[i + 2] = (B * .75 + Y * .25) * (1 - .58 * k); }
      }
      x.putImageData(d, 0, 0);
      cv.className = im.className; cv.style.cssText = im.style.cssText; cv._kind = im._kind; cv._r = r; cv.setAttribute("aria-hidden", "true");
      im.replaceWith(cv); };
    if (im.complete && im.naturalWidth) setTimeout(go, 0); else im.addEventListener("load", go, { once: true });
  }
  // 12-19 Jason "let the hanging fruit fall and other hanging things fall in storms and heavy wind at random": in strong
  // wind (sky.wind > .7), a gale or after lightning, now and then one item lets go - ripest fruit most likely - and drops
  // with gravity, a spin and drift with the wind; a ring where it lands on water, then it fades. At most a third of the
  // items go; after ~5 calm minutes they grow back (slow fade in). Reduced motion: the item only fades away.
  // ?fall=1 = storm on, about one drop every 4 s (checks).
  function storm(stage, box) {
    const L0 = window.living, force = new URLSearchParams(location.search).get("fall") === "1", rm = matchMedia("(prefers-reduced-motion: reduce)");
    let mask = null;
    if (L0 && L0.scene && L0.scene.water) { const m = new Image();
      m.onload = () => { const c = document.createElement("canvas"); c.width = 160; c.height = Math.max(1, Math.round(160 * L0.scene.h / L0.scene.w));
        const g = c.getContext("2d", { willReadFrequently: true }); g.drawImage(m, 0, 0, c.width, c.height);
        mask = { w: c.width, h: c.height, a: g.getImageData(0, 0, c.width, c.height).data }; };
      m.src = new URL(L0.scene.water, location.href).href; }
    const water = (u, v) => !!mask && u > 0 && u < 1 && v > 0 && v < 1 && mask.a[(Math.floor(v * mask.h) * mask.w + Math.floor(u * mask.w)) * 4 + 3] > 200;
    const gone = []; let calm = 0, last = performance.now(), stormT = -1e9, told = false;
    setInterval(() => {
      const now = performance.now(), dt = Math.min(2, (now - last) / 1000); last = now; if (document.hidden) return;
      const s = window.gardenSky || {}; if (((L0 && L0.flash) || 0) > .1) stormT = now;
      const k = force ? 1 : Math.min(1.5, Math.max(0, ((s.wind || 0) - .7) / .3) + (s.gale || 0) + (now - stormT < 6e4 ? .6 : 0));
      const items = [...box.querySelectorAll(".hang-branch > .hang-item:not(.vine)")].filter(e => !e._gone);
      if (k > 0) { calm = 0; if (Math.random() < (force ? dt / 4 : k * dt / 90) && gone.length < (items.length + gone.length) / 3) drop(items, s); }
      else if (gone.length && (calm += dt) > 300) { calm = 0; regrow(); }
    }, 500);
    function drop(items, s) {
      if (!items.length) return;
      let tot = 0; const w = items.map(e => { const x = e._kind === "fruit" ? .15 + (e._r ?? .6) : .35; tot += x; return x; });
      let r = Math.random() * tot, i = 0; while (i < w.length - 1 && (r -= w[i]) > 0) i++;
      const el = items[i]; el._gone = true; gone.push(el);
      if (!told && window.Living && window.Living.note) { told = true; window.Living.note(el._kind === "fruit" ? "Fruit falling in the wind" : "Things falling in the wind", "fall", 60 * 60e3); }
      if (rm.matches) { el.style.transition = "opacity 1.2s"; el.style.opacity = "0"; return; }
      const S = stage.getBoundingClientRect(), R = el.getBoundingClientRect(), pic = stage.querySelector(":scope > .pic") || stage, P = pic.getBoundingClientRect();
      let f; if (el.tagName === "CANVAS") { f = document.createElement("canvas"); f.width = el.width; f.height = el.height; f.getContext("2d").drawImage(el, 0, 0); }
      else f = el.cloneNode(false);
      f.className = "hang-drop"; f.removeAttribute("style"); f.setAttribute("aria-hidden", "true");
      const x0 = R.left - S.left, y0 = R.top - S.top;
      Object.assign(f.style, { left: x0 + "px", top: y0 + "px", width: R.width + "px" });
      const layer = box.querySelector(":scope > .hang-fall") || box.appendChild(Object.assign(document.createElement("div"), { className: "hang-fall" }));
      layer.append(f); el.style.visibility = "hidden";   // the tip is empty now
      const vEnd = .62 + Math.random() * .33, yEnd = Math.max(y0 + 40, P.top - S.top + P.height * vEnd - R.height * .5);
      const dx = (Math.random() < .5 ? -1 : 1) * (.3 + (s.wind || .5)) * S.width * .04, dy = yEnd - y0, rot = (Math.random() < .5 ? -1 : 1) * (120 + Math.random() * 300);
      const end = `translate(${dx.toFixed(1)}px, ${dy.toFixed(1)}px) rotate(${rot.toFixed(0)}deg)`, dur = Math.min(2400, 500 + dy * 1.4);
      f.animate([{ transform: "translate(0, 0) rotate(0deg)" }, { transform: end }], { duration: dur, easing: "cubic-bezier(.45, 0, .9, .55)", fill: "forwards" })
        .finished.then(() => {
          const u = (x0 + dx + R.width / 2 - (P.left - S.left)) / P.width, v = (y0 + dy + R.height / 2 - (P.top - S.top)) / P.height, wet = water(u, v);
          if (wet && L0 && L0.rings) L0.rings.push({ x: u, y: v, r: 0, m: 60, v: .45 });
          return f.animate([{ transform: end, opacity: 1 }, { transform: end + (wet ? " translateY(6px) scale(.8)" : " scale(.92)"), opacity: 0 }], { duration: wet ? 600 : 1400, fill: "forwards" }).finished;
        }).then(() => f.remove(), () => f.remove());
    }
    function regrow() {
      for (const e of gone.splice(0)) { e._gone = false; e.style.transition = "none"; e.style.opacity = "0"; e.style.visibility = "";
        requestAnimationFrame(() => requestAnimationFrame(() => { e.style.transition = "opacity 4s"; e.style.opacity = ""; })); }
    }
  }
'''
rep("  function start(tries) {\n", RIPE + "  function start(tries) {\n")
open(p, "w", encoding="utf-8").write(s)

c = d + "addon.css"
cs = open(c, encoding="utf-8").read()
if ".hang-fall" not in cs:
    cs += ("/* 12-19 storm drops (addon.js storm): a falling copy of the item, moved with the Web Animations API */\n"
           ".hang-fall { position: absolute; inset: 0; pointer-events: none }\n"
           ".hang-drop { position: absolute; height: auto; will-change: transform }\n")
    open(c, "w", encoding="utf-8").write(cs)
print("patched", d)
