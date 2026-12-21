"""12-18 ivy-pond beta page: numbered changes, a screenshot each, a checkbox to approve each (saved in the browser).
Writes out/index.html + beta.css + beta.js + shots/*.jpg; the engine copy goes to out/app/ (deploy step)."""
import os, shutil, html
CH = [
 (1, "Plants that match the meadow", "Real-looking meadow grasses, reeds and white wildflowers (meadowsweet, yarrow, Queen Anne's lace), drawn with see-through edges and placed fresh on each load. The red plant and the round boxwood balls are gone."),
 (2, "Back grass band made of separate clumps", "The far bank is rebuilt from about 46 separate clumps side by side. A breeze travels across the row, so each clump bends a moment after its neighbour."),
 (3, "Water lilies and lotus on the pond", "Pink water lilies and lotus float on the open water, only where the water really is, bigger when nearer. Each has a live reflection."),
 (4, "Lilies as their own sprites", "The photo's own white lilies are cut out as 40 separate sprites at their exact spot (the near bank is split into butt-joined tiles that sway together, gently). Under them is a ivy-free copy of the photo, so the lilies move in the breeze instead of being painted on. At rest it rebuilds the photo pixel for pixel. Hydrangeas are parked for now."),
 (5, "Different trees on the far bank", "An oak, a weeping willow, a crooked old oak and a wild hawthorn, never the same tree twice, softened by distance haze like the photo's own far trees."),
 (6, "Tree feet blend into the ground", "Each tree and bush gets a base (grass, ferns, weeds, brambles, leaves) tinted to the photo's own ground colour at that spot. Some trunks get moss, ivy or lichen."),
 (7, "Cleaner reflections", "Reflections of the new plants move with ripples and wind, without the stripes."),
 (8, "Ravens", "A real 3D raven (free model, rendered on the PC). Groups of 4 to 8 fly one way across the top of the sky, any direction, with uneven gaps and their own wing timing. Only one group at a time."),
 (9, "Evening light on the new plants", "The new plants darken and warm with the evening like the rest of the picture."),
 (10, "Storm", "In a storm every new plant bends harder, with gusts rolling across."),
]
os.makedirs("out/shots", exist_ok=True)
for f in ("beta.css", "beta.js"): shutil.copy(f, "out/" + f)
items = []
for n, t, d in CH:
    src = f"shots/{n:02d}.jpg"
    if os.path.exists(src): shutil.copy(src, "out/" + src)
    items.append(f"""  <li>
   <div><h2>{n}. {html.escape(t)}</h2><p>{html.escape(d)}</p>
    <label><input type="checkbox" data-n="{n}"><span>Work this in</span></label></div>
   <figure><img src="{src}" alt="{html.escape(t)} in the ivy-pond beta" loading="lazy" width="1270" height="720"><figcaption>Summer day unless the change is about time or weather.</figcaption></figure>
  </li>""")
open("out/index.html", "w", encoding="utf-8").write(f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Ivy pond beta: approve changes</title><link rel="stylesheet" href="beta.css"></head>
<body><main>
 <h1>Ivy pond beta</h1>
 <p class="lead">Each change has its own number and picture. Tick the ones to work into the live ivy pond. Your ticks stay in this browser; send me the numbers in the bar at the bottom.</p>
 <a class="open" href="app/living.html?scene=ivy-pond&amp;season=summer&amp;time=day&amp;wx=clear">Open the beta scene</a>
 <ol>
{chr(10).join(items)}
 </ol>
</main>
<p class="sum" role="status">Approved: <span>none yet</span></p>
<script src="beta.js"></script></body></html>
""")
print("ok", len(CH))
