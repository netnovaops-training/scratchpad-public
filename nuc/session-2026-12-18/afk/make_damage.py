# make_damage.py - 12-18: storm-damage files for ANY Living Scene (living-damage.js). Finds the white/pale flower heads in
# a scene's base picture and paints them out (OpenCV inpaint). Usage: make_damage.py <base.webp> <out dir> [top 0..1]
# Out: <out>/damage-repair-v1.webp (RGBA, transparent except repaired heads) + <out>/damage-heads-v1.json [[x, y, r]]
# in photo 0..1; then add damage_repair / damage_heads to the scene's manifest entry. First used on ivy-pond (51 heads).
import cv2, numpy as np, json, sys, os
OUT = sys.argv[2] if len(sys.argv) > 2 else "."; TOP = float(sys.argv[3]) if len(sys.argv) > 3 else .40
im = cv2.imread(sys.argv[1]); h, w = im.shape[:2]
hsv = cv2.cvtColor(im, cv2.COLOR_BGR2HSV)
m = ((hsv[..., 2] > 200) & (hsv[..., 1] < 45)).astype(np.uint8) * 255
m[:int(h * TOP)] = 0                                  # only the near bank and the pond (far bank heads are too small to read)
m[:, :int(w * .07)] = 0                               # gravel path
m = cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
dist = cv2.distanceTransform(m, cv2.DIST_L2, 3)       # split touching heads: one seed per bright core
core = (dist > 2.5).astype(np.uint8)
n, lab, st, cen = cv2.connectedComponentsWithStats(core)
heads = []
for c, s in zip(cen[1:], st[1:]):
    if s[4] < 25: continue
    r = int(max(s[2], s[3]) / 2) + 7
    if r > 34: continue                               # very large blobs are not single heads (sunlit water / clusters)
    heads.append((int(c[0]), int(c[1]), r))
area = np.zeros((h, w), np.uint8)
for x, y, r in heads: cv2.circle(area, (x, y), r + 8, 255, -1)
# the hole = every white pixel near a head, grown 6 px so no petal edge bleeds into the repair
hole = cv2.bitwise_and(cv2.dilate(((hsv[..., 2] > 165) & (hsv[..., 1] < 70)).astype(np.uint8) * 255, np.ones((13, 13), np.uint8)), area)
fix = cv2.inpaint(im, hole, 9, cv2.INPAINT_TELEA)
fix = cv2.GaussianBlur(fix, (3, 3), 0)
alpha = cv2.GaussianBlur(hole, (9, 9), 0)
out = np.dstack([fix, alpha]); out[alpha == 0] = 0
cv2.imwrite(os.path.join(OUT, "damage-repair-v1.webp"), out, [cv2.IMWRITE_WEBP_QUALITY, 90])
json.dump([[round(x / w, 4), round(y / h, 4), round(r / w, 4)] for x, y, r in heads], open(os.path.join(OUT, "damage-heads-v1.json"), "w"))
vis = im.copy(); a = alpha[..., None] / 255.0; vis = (vis * (1 - a) + fix * a).astype(np.uint8)
cv2.imwrite(os.path.join(OUT, "all-torn-preview.jpg"), cv2.resize(vis, (w * 2 // 3, h * 2 // 3)))
print(len(heads), "heads")
