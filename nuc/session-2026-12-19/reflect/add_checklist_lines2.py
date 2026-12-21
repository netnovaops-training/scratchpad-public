"""12-19 beta checklist: live pond mirror, jet, cat's paws, frog cluster gone (edit in place)."""
import os
p = os.path.expanduser("~/nuc-homelab/web/public/wall/ivy-beta/index.html")
f = open(p, "r+"); s = f.read()
anchor = '<input type="checkbox" name="add" value="reflect-sky">'
i = s.index(anchor); j = s.index("</label>\n", i) + len("</label>\n")
lines = [
 ('mirror-live', 'Live pond mirror: the water now mirrors the drawn sky and treeline as it changes (sunset colour, night sky, clouds, birds, planes, rainbow, moon) instead of the photo\'s fixed tree reflection; strongest at the back of the pond, ivy pads and flowers left alone. Works for any scene with water (each scene sets its mirror line). Compare: <a href="app/beta.html?time=evening&amp;wx=partly">live</a>, <a href="app/beta.html?time=evening&amp;wx=partly&amp;mirror=0">old</a>'),
 ('jet', 'A jet about every 20 minutes, day or night, flying any direction from one side to another: blinking red and green wing lights, a white tail strobe, twin trails, and the lights streak on the water below. The small distant contrail planes stay too. Preview: <a href="app/beta.html?time=night&amp;wx=clear&amp;plane=1">night</a>, <a href="app/beta.html?time=day&amp;wx=clear&amp;plane=1">day</a>'),
 ('catpaws', 'Wind on the water: patches of fine ripples drift across the pond with the wind, few in a breeze, many in a gale, breaking up the reflection; a slow faint swell rolls in all the time. Preview: <a href="app/beta.html?time=day&amp;wx=wind">wind</a>, <a href="app/beta.html?time=day&amp;wx=calm">calm</a>'),
 ('no-frogs', 'Frog cluster removed; the alligator still rises, looks around, smiles and sinks.'),
]
add = "".join(f'  <label><input type="checkbox" name="add" value="{v}"> {t} <span class="tag">beta</span></label>\n' for v, t in lines if f'value="{v}"' not in s)
s = s[:j] + add + s[j:]
f.seek(0); f.write(s); f.truncate(); f.close(); print("ok")
