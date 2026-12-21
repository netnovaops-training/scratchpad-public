"""12-19 candidate spots on the far treeline canopies for tiny distant fruit / honeycombs (hang add-on "far").
Reads foliage-t1.png alpha (extended to the treeline trees), keeps points well inside a canopy (5 px erosion) in the
treeline band of the picture (y .025-.13 of the photo; above that is the sky strip), min spacing 22 px.
Prints JSON [[x,y],...] as fractions of the photo, for addon.json far.pts."""
import json, random
import numpy as np, cv2
a = cv2.imread("foliage-t1.png", cv2.IMREAD_UNCHANGED)[:, :, 3]
h, w = a.shape
inside = cv2.erode((a > 250).astype(np.uint8), np.ones((11, 11), np.uint8))
ys, xs = np.nonzero(inside[int(.025 * h):int(.13 * h), int(.03 * w):int(.97 * w)])
ys += int(.025 * h); xs += int(.03 * w)
idx = list(range(len(xs))); random.seed(19); random.shuffle(idx)
pts = []
for i in idx:
    x, y = xs[i], ys[i]
    if all((x - px) ** 2 + (y - py) ** 2 > 22 ** 2 for px, py in pts): pts.append((x, y))
    if len(pts) >= 160: break
print(len(pts), "points")
json.dump([[round(x / w, 4), round(y / h, 4)] for x, y in pts], open("far_points.json", "w"))
v = cv2.imread("base-v9.webp")
for x, y in pts: cv2.circle(v, (int(x), int(y)), 3, (0, 0, 255), -1)
cv2.imwrite("far_points.jpg", v[:160])
