"""patch_fxsky.py - 12-18 Jason "extend the fireflies, bugs and pollen up into the new sky ... match the new sky line".
The fx canvas moves out of .pic to the top of the stage (over the sky strip); H stays the PHOTO height and the drawing
is shifted by OY, so every position keeps its 0..1 photo meaning and negative y reaches up into the strip.
Usage: py -3.12 -I patch_fxsky.py s-living.js w-living.js"""
import sys
R = [
 ('stage.append(band);   // 12-18: above the picture, its .3% overlap hides the seam',
  'stage.append(band);   // 12-18: above the picture, its .3% overlap hides the seam\n      stage.append(fx);   // 12-18: fireflies / pollen / rain over the whole picture, sky strip included (was under the strip)'),
 ('let W = 0, H = 0;', 'let W = 0, H = 0, OY = 0;\n    const EXF = fx.parentNode === stage ? ex : 0;   // 12-18: strip height in photo heights (fx spans strip + photo)'),
 ('ctx.clearRect(0, 0, W, H);', 'ctx.setTransform(1, 0, 0, 1, 0, OY); ctx.clearRect(0, -OY, W, H + OY);   // y 0 = photo top; the strip is y < 0'),
 ('const flies = Array.from({ length: 26 }, () => ({ x: R(0, 1), y: R(.15, .8),',
  'const flies = Array.from({ length: EXF ? 34 : 26 }, () => ({ x: R(0, 1), y: R(EXF ? -.05 : .15, .8),'),
 ('q.y = Math.min(.85, Math.max(want.flies ? .1 : -.2, q.y + q.vy * f));',
  'q.y = Math.min(.85, Math.max(want.flies ? (EXF ? -.06 : .1) : -.2 - EXF, q.y + q.vy * f));   // 12-18 up to just over the new tree tops'),
 ('const motes = Array.from({ length: 150 }, (_, i) => ({ x: R(0, 1), y: R(.05, .95),',
  'const motes = Array.from({ length: EXF ? 200 : 150 }, (_, i) => ({ x: R(0, 1), y: R(EXF ? -.2 : .05, .95),'),
 ('if (m.x > 1.02) { m.x = -.02; m.y = R(.05, .95); } if (m.y < .02) m.y = .95;',
  'if (m.x > 1.02) { m.x = -.02; m.y = R(EXF ? -.2 : .05, .95); } if (m.y < (EXF ? -.24 : .02)) m.y = .95;   // 12-18 up into the sky under the branches'),
 ('Object.assign(d, { on: true, y: R(-.25, 0), x: R(-.05, 1) });', 'Object.assign(d, { on: true, y: R(-.25, 0) - EXF, x: R(-.05, 1) });'),
 ('d.y = R(-.1, 0); d.x = R(-.05, 1);', 'd.y = R(-.1, 0) - EXF; d.x = R(-.05, 1);'),
 ('Object.assign(q, { on: true, y: R(-.15, -.02), x: R(-.3, .9) });', 'Object.assign(q, { on: true, y: R(-.15, -.02) - EXF, x: R(-.3, .9) });'),
 ('q.y = R(-.1, 0); q.x = R(-.3, .9);', 'q.y = R(-.1, 0) - EXF; q.x = R(-.3, .9);'),
 ('Object.assign(s, { on: true, y: R(-.1, 0), x: R(0, 1) });', 'Object.assign(s, { on: true, y: R(-.1, 0) - EXF, x: R(0, 1) });'),
 ('s.y = R(-.05, 0); s.x = R(0, 1);', 's.y = R(-.05, 0) - EXF; s.x = R(0, 1);'),
]
FIT = {"H = fx.height = fx.clientHeight * dpr(); };": "fx.height = fx.clientHeight * dpr(); H = fx.height / (1 + EXF); OY = fx.height - H; };",
       "H = fx.height = fx.clientHeight * devicePixelRatio; };": "fx.height = fx.clientHeight * devicePixelRatio; H = fx.height / (1 + EXF); OY = fx.height - H; };"}
for fn in sys.argv[1:]:
    s = open(fn, encoding="utf-8").read()
    assert "EXF" not in s, fn
    for a, b in R:
        assert s.count(a) == 1, (fn, a[:50], s.count(a)); s = s.replace(a, b)
    n = 0
    for a, b in FIT.items():
        if a in s: s = s.replace(a, b); n += 1
    assert n == 1, fn
    open(fn, "w", encoding="utf-8").write(s); print("patched", fn)
