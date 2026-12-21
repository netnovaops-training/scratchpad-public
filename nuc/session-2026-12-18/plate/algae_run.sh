# 12-18 v2: v1 (strength .99) gave neon blobs + teal water. Now strength .5, muted prompt, 10 px feather.
P='calm pond water surface with a light natural scattering of tiny olive green duckweed specks and faint thin strands of algae, muted natural colors, reflection of grey sky, realistic photo'
N='neon, bright green, lime, saturated, blobs, circles, teal, cyan, scum, foam, sludge, trash, oil, cartoon, painting, ivy pads, flowers'
A='[[0.62,0.62],[0.70,0.60],[0.80,0.62],[0.79,0.70],[0.70,0.72],[0.63,0.69]]'
B='[[0.84,0.63],[0.95,0.62],[1.0,0.66],[1.0,0.74],[0.90,0.73],[0.85,0.69]]'
for s in 7 21; do for st in 0.45 0.6; do
 python zoom_inpaint.py ivy-plate.webp a.webp "$P" "$N" "$A" $s 0.58,0.56,0.84,0.76 $st 10
 python zoom_inpaint.py a.webp algae-$s-$st.webp "$P" "$N" "$B" $s 0.80,0.58,1.0,0.78 $st 10
done; done
