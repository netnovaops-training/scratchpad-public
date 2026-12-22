"""RESCAN-12-21 (Jason: "on bad scanning ask to rescan"): after the page is flattened, check it is sharp, bright
enough, has ink, and has no big glare spot. If not, say why and put "Take it again" first (Use stays possible)."""
p = "/home/user/print-dammit/static/cam.js"; s = open(p, encoding="utf-8").read()
R = [
 ("    ox.putImageData(od, 0, 0); return out;\n  }",
  "    let glare = 0; for (let i = 0; i < n; i += 7) if (Lm[i] >= 250) glare++;\n"
  "    out.q = {paper: hi, span: hi - lo, glare: glare * 7 / n};   // RESCAN-12-21 raw light levels\n"
  "    ox.putImageData(od, 0, 0); return out;\n  }\n"
  "  function sharp(c) {   // RESCAN-12-21: mean edge strength on a 500 px copy (blurry pages score low)\n"
  "    const w = 500, h = Math.round(500 * c.height / c.width), t = document.createElement(\"canvas\"); t.width = w; t.height = h;\n"
  "    const x = t.getContext(\"2d\"); x.drawImage(c, 0, 0, w, h); const g = x.getImageData(0, 0, w, h).data; let sum = 0, k = 0;\n"
  "    for (let y = 1; y < h - 1; y += 2) for (let i = 1; i < w - 1; i += 2) { const o = (y * w + i) * 4;\n"
  "      const l = Math.abs(4 * g[o] - g[o - 4] - g[o + 4] - g[o - w * 4] - g[o + w * 4]); if (l > 40) sum++; k++; }\n"
  "    return sum / k;\n  }\n"
  "  function badWhy(c) {\n"
  "    const q = c.q || {}, e = sharp(c);\n"
  "    if (q.paper < 70) return \"It's too dark to read. Turn on a light or move near a window, then take it again.\";\n"
  "    if (q.glare > 0.08) return \"There's a bright shine on the paper. Tilt the phone a little and take it again.\";\n"
  "    if (q.span < 35 || e < 0.004) return \"No words showed up. Check the whole paper is in view, then take it again.\";\n"
  "    if (e < 0.012) return \"It looks blurry. Hold the phone still and take it again.\";\n"
  "    return \"\";\n  }"),
 ('    d.querySelector(".s2msg").textContent = "Can you read the words?"; d.querySelector(".s2use").focus();\n',
  '    const why = badWhy(page), again = d.querySelector(".s2again"); d.dataset.bad = why ? 1 : "";   // RESCAN-12-21\n'
  '    again.classList.toggle("first", !!why); d.querySelector(".s2a").prepend(why ? again : d.querySelector(".s2use"));\n'
  '    d.querySelector(".s2msg").textContent = why || "Can you read the words?"; (why ? again : d.querySelector(".s2use")).focus();\n'),
]
for a, b in R:
    assert s.count(a) == 1, a[:60]; s = s.replace(a, b)
open(p, "w", encoding="utf-8").write(s); print("ok")
