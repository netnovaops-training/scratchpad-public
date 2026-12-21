"""12-20 afk: beta checklist lines for this run: dragonfly depth now live, water marks (live), and the speed-up (beta,
with measured before/after and links to app/before.html (old code) and app/beta.html (new)). In place, r+ / truncate."""
p = "/home/user/nuc-homelab/web/public/wall/ivy-beta/index.html"
f = open(p, "r+", encoding="utf-8"); s = f.read()
old = '(Time: Day, Calm) <span class="tag">beta</span></label>'
assert s.count(old) == 1
new = ('(Time: Day, Calm) <span class="tag">live since 12-20</span></label>\n'
  '  <label><input type="checkbox" checked disabled> Marks on the water: floating lanterns send out soft rings in their own warm light as they bob, and dragonflies skimming low leave small rings behind them. Preview: <a href="app/beta.html?add=lanterns&amp;time=night&amp;wx=clear">lanterns</a>, <a href="app/beta.html?time=day&amp;wx=calm">dragonflies</a> <span class="tag">live since 12-20</span></label>\n'
  '  <label><input type="checkbox" checked disabled> Smoother on slow phones and TVs (looks the same): the tree sway now draws touching leaf tiles that move together as one piece and skips frames where nothing moved a whole pixel (was about 1,570 separate draws, 30 times a second), and the sun-behind-leaves check reads the leaves from memory instead of from the graphics card. Measured on this PC with the processor slowed to phone speed, daytime: 4x slower 27 fps before, 55 fps after; 6x slower 19 fps before, 24 fps after; at full speed the main thread is busy 17% of the time instead of 27%. Compare: <a href="app/before.html?time=day&amp;wx=breeze">before</a>, <a href="app/beta.html?time=day&amp;wx=breeze">after</a> <span class="tag">beta</span></label>')
s = s.replace(old, new); f.seek(0); f.write(s); f.truncate(); f.close(); print("lines added")
