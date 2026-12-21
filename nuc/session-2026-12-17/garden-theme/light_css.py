"""12-17: item filter uses the picture's light (--gb, --gs, --gw from lightItems) on top of the drift variations;
replaces the fixed night darkening. Also fixes the sky mask URL (a relative url() in a custom property resolves
against the stylesheet, so it pointed at /home/themes/garden/...)."""
import pathlib, sys, re
w = pathlib.Path(sys.argv[1]); css = w / "themes/garden.css"; js = w / "garden.js"
c = css.read_text()
F = ("filter: hue-rotate(var(--hue, 0deg)) sepia(var(--gw, 0)) saturate(calc(var(--sat, 1) * var(--gs, 1))) "
     "brightness(calc(var(--bri, 1) * var(--gb, 1))) drop-shadow(0 4px 3px rgb(0 0 0 / .28)); }")
a = re.search(r"\.gaddon\.gg \{ left: 0; top: 0; width: auto; transform: translate\(-50%, -100%\); filter: [^}]*\}", c); assert a
c = c[:a.start()] + ".gaddon.gg { left: 0; top: 0; width: auto; transform: translate(-50%, -100%); " + F + c[a.end():]
b = re.search(r"\.night \.gaddon\.gg \{ filter: [^}]*\}", c); assert b
c = c[:b.start()] + "/* 12-17 night: lightItems() measures the dark picture, no fixed darkening */" + c[b.end():]
css.write_text(c)
s = js.read_text(); o = 'fx.style.setProperty("--skymask", "url(" + BASE + "skymask/" + whole + ".png)");'
assert s.count(o) == 1
s = s.replace(o, 'fx.style.setProperty("--skymask", "url(\\"" + new URL(BASE + "skymask/" + whole + ".png", location.href).href + "\\")");')
js.write_text(s); print("ok")
