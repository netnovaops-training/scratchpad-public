"""12-17: ground() keeps items apart. Each placed thing takes a box (width from the item's aspect, height from metres);
a new item is skipped on a spot where its box would cover an earlier one. Screens showed the bridge on the patio set,
the wind-spinner on the bed and the gardener on the chair."""
import pathlib, sys
p = pathlib.Path(sys.argv[1]); s = p.read_text()
old_bed = '    if (have("addon", "bed-" + place)) put.push(["addon/bed-" + place + ".webp", 1.0, bedSpot]);\n'
new_bed = ('    // box of a thing in picture units: [left, right, top, bottom]; a = width / height of the cut-out\n'
           '    const boxOf = (m, a, [x, y, s]) => { const h = m * s * MPX, w = h * a * IMG_H / IMG_W; return [x - w / 2, x + w / 2, y - h, y]; };\n'
           '    const hits = (b) => put.some((p) => { const o = p[3]; return b[0] < o[1] - .01 && b[1] > o[0] + .01 && b[2] < o[3] && b[3] > o[2]; });\n'
           '    if (have("addon", "bed-" + place)) put.push(["addon/bed-" + place + ".webp", 1.0, bedSpot, boxOf(1.0, 1.7, bedSpot)]);\n')
old_find = '    const i = pool.findIndex(([f, m]) => (m < 2 || s < .45) && (m >= .5 || s > .35) &&\n'
new_find = '    const i = pool.findIndex(([f, m, , , a]) => (m < 2 || s < .45) && (m >= .5 || s > .35) && !hits(boxOf(m, a || 1, spot)) &&\n'
old_push = '      const [f, m] = pool.splice(i, 1)[0]; if (PEOPLE.test(f)) people++; if (ANIMAL.test(f)) animals++;\n      put.push([f, m, spot]);\n'
new_push = '      const [f, m, , , a] = pool.splice(i, 1)[0]; if (PEOPLE.test(f)) people++; if (ANIMAL.test(f)) animals++;\n      put.push([f, m, spot, boxOf(m, a || 1, spot)]);\n'
for o, n in ((old_bed, new_bed), (old_find, new_find), (old_push, new_push)):
    assert s.count(o) == 1, o[:50]; s = s.replace(o, n)
p.write_text(s); print("ok")
