"""12-17 (Jason: "as the time fades into nighttime ... it does get a little brighter and a little dimmer", by
scripting, no new pictures): one colour wash (multiply) over the whole scene, blended between key times of day and
moved every minute. A picture already drawn at night gets half the wash (it is dark already)."""
import pathlib, sys
w = pathlib.Path(sys.argv[1]); js = w / "garden.js"; css = w / "themes/garden.css"; s = js.read_text()
fn = '''  // ---------- 12-17 time-of-day light: [hour, r, g, b, strength] blended between neighbours ----------
  const TINT = [[0, 20, 30, 80, .5], [5, 20, 30, 80, .5], [6, 255, 150, 140, .3], [7.5, 255, 215, 180, .12], [10, 255, 255, 255, 0],
    [16, 255, 255, 255, 0], [17.5, 255, 190, 110, .18], [19, 240, 120, 90, .32], [20.5, 50, 50, 120, .45], [24, 20, 30, 80, .5]];
  function tint() {
    const el = g.scene && g.scene.querySelector(".gtint"); if (!el) return;
    const d = NOW(), h = d.getHours() + d.getMinutes() / 60;
    let i = 0; while (i < TINT.length - 2 && TINT[i + 1][0] <= h) i++;
    const [h0, ...a] = TINT[i], [h1, ...b] = TINT[i + 1], t = Math.min(1, Math.max(0, (h - h0) / (h1 - h0)));
    const v = a.map((x, k) => x + (b[k] - x) * t), dark = g.scene.classList.contains("night") ? .5 : 1;
    el.style.backgroundColor = "rgb(" + v.slice(0, 3).map(Math.round).join(" ") + " / " + (v[3] * dark).toFixed(3) + ")";
  }
  setInterval(() => { if (g.on && !document.hidden) tint(); }, 60 * 1000);
'''
a = "  function scene() {"; assert s.count(a) == 1; s = s.replace(a, fn + a)
o = "    box.append(skyEl);\n"; assert s.count(o) == 1
s = s.replace(o, o + '    const tintEl = document.createElement("div"); tintEl.className = "gtint"; box.append(tintEl);   // 12-17 time-of-day light\n')
o = "    g.scene = box; groundLayout();\n"; assert s.count(o) == 1; s = s.replace(o, "    g.scene = box; groundLayout(); tint();\n")
js.write_text(s)
c = css.read_text()
c += ("\n/* 12-17 time-of-day light (garden.js tint()): over the picture and the items, under nothing you click */\n"
      ".gtint { position: absolute; inset: 0; pointer-events: none; mix-blend-mode: multiply; z-index: 2; transition: background-color 50s linear; }\n"
      ".gground { z-index: 1; }\n")
css.write_text(c); print("ok")
