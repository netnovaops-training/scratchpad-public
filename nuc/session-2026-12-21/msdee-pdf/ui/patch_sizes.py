"""SIZES-12-21 (Jason: "a known 8.5 x 11 vs a business card can always be captured and the dimensions known"):
after the corners are found, the page's long/short ratio is compared with known papers. Within 6 % it snaps to the
exact shape (fixes the slant a phone at an angle adds) and names it. Only the shape can be known from a photo, not
the true size (distance is unknown), so the name is a best guess the person sees."""
p = "/home/user/print-dammit/static/cam.js"; s = open(p, encoding="utf-8").read()
a = "    const z = Math.min(1, 2600 / Math.max(ow, oh)); ow = Math.round(ow * z); oh = Math.round(oh * z);\n"
b = ("    const KNOWN = [[\"Letter page (8½ × 11)\", 11 / 8.5], [\"Business card\", 3.5 / 2], [\"Photo (4 × 6)\", 1.5], [\"Square note\", 1]];   // SIZES-12-21\n"
     "    let kind = \"\"; { const r = Math.max(ow, oh) / Math.min(ow, oh); const k = KNOWN.map(([n, v]) => [n, v, Math.abs(r - v) / v]).sort((x, y) => x[2] - y[2])[0];\n"
     "      if (k[2] < 0.06) { kind = k[0]; if (oh >= ow) oh = ow * k[1]; else ow = oh * k[1]; } }\n"
     + a)
assert s.count(a) == 1; s = s.replace(a, b)
a = "    ox.putImageData(od, 0, 0); return out;\n  }"
b = "    out.kind = kind; ox.putImageData(od, 0, 0); return out;\n  }"
assert s.count(a) == 1; s = s.replace(a, b)
a = '    d.querySelector(".s2msg").textContent = why || "Can you read the words?";'
b = '    d.querySelector(".s2msg").textContent = why || (page.kind ? page.kind + " found. " : "") + "Can you read the words?";'
assert s.count(a) == 1; s = s.replace(a, b)
open(p, "w", encoding="utf-8").write(s); print("ok")
