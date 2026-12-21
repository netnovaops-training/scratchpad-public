"""make_layers.py - 12-18 split sky for ivy-pond (Jason: "separate it and then color it differently than the rest
of the background instead of doing it all at once"; bring back the overhanging "foreground foliage").

The 12-17 picture stays untouched. Above it sits a strip of 256 scene rows. One sky painter (living-sky.js) draws the
whole open sky (strip + the photo's own sky gaps, rows 0..PH of the picture); this script makes the two still layers
it needs, both 1536 x (256 + PH):
  sky-trees[-winter].webp  RGBA: the outpainted trees / overhanging branches (take 1, seed 11) with the sky keyed out;
                           in the photo rows only where the photo shows sky (branch tips hanging over it)
  sky-mask.png             L: where the painter may draw sky (strip: everywhere; photo rows: the photo's sky mask)
Usage: python make_layers.py   (inputs in this folder, outputs in layers/)
Outcome: see README / DONE-LOG 12-18."""
import os
import numpy as np
from PIL import Image, ImageFilter

BAND, PH = 256, 80
ERASE = {"sky-trees": [(660, 140, 905, BAND + 24)]}   # the floating bush mid-strip; strip rows; photo sky ends at row ~75
os.makedirs("layers", exist_ok=True)
CROWNS = True   # 12-18: on (the "mountain" Jason disliked was the fix_fringe.py blur test, never deployed)


def sky_mask_photo():
    """Photo sky (12-17 skypack R) for rows 0..PH: raw (the matte) and grown ~4 px (where the painter may draw; the
    photo's own leaves are laid back over the grown edge by the matte, so no bright fringe and no grey halo)."""
    r = Image.open("skypack-1217.png").convert("RGB").split()[0].crop((0, 0, 1536, PH))
    a = np.clip((np.asarray(r, float) - 60) / 120, 0, 1)
    m = Image.fromarray((a * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(3)).filter(ImageFilter.GaussianBlur(.5))
    return a, np.asarray(m, float) / 255


def crowns(photo, a, seed):
    """Trees that touch the photo's top edge got a flat cut at the strip. Give each a leafy crown: the photo's own
    foliage mirrored upward, inside an uneven rounded outline (12-18 Jason: pieces "not actually touching")."""
    rng = np.random.default_rng(seed)
    top = 1 - a[0:4].mean(0)                                      # 1 where a tree reaches row 0
    top = np.asarray(Image.fromarray((top * 255).astype(np.uint8)[None].repeat(8, 0)).filter(ImageFilter.GaussianBlur(3)), float)[4] / 255
    walk = np.asarray(Image.fromarray((rng.random(1536) * 255).astype(np.uint8)[None].repeat(40, 0)).filter(ImageFilter.GaussianBlur(18)), float)[20] / 255
    walk = (walk - walk.min()) / max(1e-3, np.ptp(walk))
    bump = np.asarray(Image.fromarray((rng.random(1536) * 255).astype(np.uint8)[None].repeat(20, 0)).filter(ImageFilter.GaussianBlur(5)), float)[10] / 255
    bump = (bump - bump.min()) / max(1e-3, np.ptp(bump))
    tree = top > .5; dist = np.zeros(1536)                        # columns to the nearest open sky: rounds the sides
    for sgn in (1, -1):
        run, dd = 0, np.zeros(1536)
        for i in (range(1536) if sgn > 0 else range(1535, -1, -1)):
            run = run + 1 if tree[i] else 0; dd[i] = run
        dist = dd if sgn > 0 else np.minimum(dist, dd)
    hcol = np.minimum(8 + 26 * walk + 12 * bump, 3 + dist * .55) * tree   # crown height per column, 0 over open sky
    n2 = np.asarray(Image.fromarray((rng.random((60, 1536)) * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(1.5)), float) / 255 - .5
    rgb = np.zeros((60, 1536, 3)); al = np.zeros((60, 1536))
    for d in range(1, 61):                                        # d rows above the seam
        y = 60 - d
        rgb[y] = photo[min(PH - 1, 3 + int(d * .9))]              # mirrored foliage (skip the photo's dark edge rows)
        al[y] = np.clip((hcol - d + n2[y] * 14) / 3, 0, 1)
    return rgb, al


def treeness(rgb):
    """1 = tree / branch / leaf, 0 = sky. Sky = blue over green and red, or bright and grey (haze, cloud)."""
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    mx, mn = rgb.max(-1), rgb.min(-1)
    lum, sat = (r + g + b) / 3, (mx - mn) / np.maximum(mx, 1e-3)
    blue = np.clip(((b - g) * 5 + (b - r) * 1.5 - .15) * 2.5, 0, 1) * np.clip((lum - .05) * 8, 0, 1)
    haze = np.clip((lum - .45) * 5, 0, 1) * np.clip((.22 - sat) * 6, 0, 1)
    return 1 - np.maximum(blue, haze)


def photo_trees(photo, a):
    """Mean and spread per channel of the photo's solid leaves in its top rows (the colour the branches should share)."""
    m = a < .05
    return [photo[..., c][m].mean() for c in range(3)], [photo[..., c][m].std() for c in range(3)]


GEMINI, GDX, GDY = "gemini-top.png", -6, -2   # Gemini 2.5 Flash Image (Vertex) repaint of the top; offset to the photo


def gemini_crowns(a, photo):
    """Gemini's tree tops for the 60 strip rows above the cut line, only over columns where a photo tree reaches the
    line (grown 40 px so a crown can be wider than its trunk line); its plain blue sky keyed out.
    12-18 v20: v19 showed a thin dark line + small blue blocks at the cut line (Gemini drew its own edge there, and
    the forced-solid rows took its sky pixels). Now: crown colour matched to the photo's leaves, and the last 10 rows
    fade into the photo's own row 3 (below its dark edge rows), so the crown grows out of the tree with no seam."""
    g = np.asarray(Image.open(GEMINI).convert("RGB").resize((1536, 864)), float) / 255
    g = np.roll(np.roll(g, -GDY, 0), -GDX, 1)
    rows = g[BAND - 60:BAND].copy()
    top = (1 - a[0:4].mean(0)) > .5
    cols = np.asarray(Image.fromarray((top * 255).astype(np.uint8)[None].repeat(3, 0)).filter(ImageFilter.MaxFilter(81)), float)[1] / 255
    tr = np.clip((treeness(rows) - .5) / .35, 0, 1) * cols[None]
    ref = photo_trees(photo, a); m = tr > .8
    if m.sum() > 300:
        for ch in range(3):
            s = rows[..., ch]; mu, sd = s[m].mean(), s[m].std() + 1e-3
            rows[..., ch] = np.clip((s - mu) / sd * ref[1][ch] + ref[0][ch], 0, 1) * .8 + s * .2
    rows[..., 2] = np.minimum(rows[..., 2], rows[..., 1] * .78)    # no blue-grey haze in the crowns (as the branches)
    solid = (a[0:4].mean(0) < .2) & (treeness(photo[0:6]).min(0) > .6)   # really leaves (the skypack calls some pale haze 'tree')
    for i in range(10):                                            # row BAND-10+i: k 0.1 .. 1.0 toward the photo
        k = ((i + 1) / 10) ** 1.5; y = 50 + i
        w = (k * solid * np.maximum(tr[y], i >= 6))[:, None]
        rows[y] = rows[y] * (1 - w) + photo[3 + (9 - i) // 2] * w  # mirrored photo rows, not one row repeated (streaks)
        if i >= 6: tr[y] = np.maximum(tr[y], solid * k)
    return rows, tr


def layer(src, photo_src, out, a, pm):
    im = np.asarray(Image.open(src).convert("RGB").crop((0, 0, 1536, BAND + PH)), float) / 255
    photo = np.asarray(Image.open(photo_src).convert("RGB").crop((0, 0, 1536, PH)), float) / 255
    t = np.clip((treeness(im) - .5) / .35, 0, 1)   # solid leaves only; pale haze reads as sky
    for x0, y0, x1, y1 in ERASE.get(out, []): t[y0:y1, x0:x1] = 0   # Jason 12-18: "That tree piece is not supposed to be there"
    # photo rows: the photo's own leaves (matte 1 - a) over the grown sky edge; outpainted branch tips only over its sky
    tout = t[BAND:] * a; tph = np.zeros_like(a);   # photo leaves: left to the picture itself (same tints as the rest); the grown sky covers the fringe
    use_out = tout > tph
    im[BAND:] = np.where(use_out[..., None], im[BAND:], photo); t[BAND:] = np.maximum(tout, tph)
    # 12-18 Jason "blue ... in the foreground": the AI branches carried the AI sky's blue-grey haze. Match their colour to
    # the photo's own trees (per-channel mean / spread of solid leaves), then take off any blue left at the edges.
    ref = photo_trees(photo, a); m = t[:BAND] > .8
    if m.sum() > 500:
        for ch in range(3):
            s = im[:BAND, :, ch]; mu, sd = s[m].mean(), s[m].std() + 1e-3
            im[:BAND, :, ch] = np.clip((s - mu) / sd * ref[1][ch] + ref[0][ch], 0, 1) * .85 + s * .15
    im[..., 2] = np.minimum(im[..., 2], im[..., 1] * .78)   # leaves: blue stays well under green (kills the grey-blue cast)
    # crowns on the trees cut flat at the photo's top edge, under the outpainted branches
    crgb, cal = crowns(photo, a, 7 if "winter" not in out else 8)
    if "winter" not in out and os.path.exists(GEMINI):
        crgb, cal = gemini_crowns(a, photo)   # 12-18 Jason chose "Crowns only from Gemini": real tree tops, photo below untouched
    if not CROWNS: cal = cal * 0   # 12-18 Jason: the mirrored crowns "look like a mountain" - off; the photo treeline as it is
    y0 = BAND - 60; under = cal * (1 - t[y0:BAND])
    im[y0:BAND] = (im[y0:BAND] * t[y0:BAND][..., None] + crgb * under[..., None]) / np.maximum(1e-3, (t[y0:BAND] + under))[..., None]
    t[y0:BAND] = np.clip(t[y0:BAND] + under, 0, 1)
    # cover the photo's first 3 rows under each crown with the rows just below them (its edge rows run dark)
    # v20: everywhere the photo is not sky, not only under crowns (its dark row 0-3 showed as a thin line in v19)
    edge = (1 - a[0:4].max(0)) * (treeness(photo[0:4]).min(0) > .6)   # v22: real leaves only (over pale haze it pasted a dark band)
    for r in range(4):
        im[BAND + r] = np.where(edge[:, None] > t[BAND + r][:, None], photo[4 + r], im[BAND + r]); t[BAND + r] = np.maximum(t[BAND + r], edge)
    # v23: under the crowns the photo's first rows are often pale old sky that the skypack calls "tree" (seen live as a
    # light band along the cut, e.g. x 290: 154,171,177). Carry the crown's leaves down over it (mirrored rows) until the
    # photo's real leaves start; at most 14 rows; never over the photo's real sky.
    tp = treeness(photo); open_ = cal[-1] > .5
    for r in range(14):
        hazy = open_ & (tp[r] < .6) & (a[r] < .5)
        if not hazy.any(): break
        im[BAND + r] = np.where(hazy[:, None], im[BAND - 1 - (r % 8)], im[BAND + r]); t[BAND + r] = np.maximum(t[BAND + r], hazy * 1.)
        open_ = hazy
    # v24: the live shader blends a trace of sky into the photo's top rows (a bluish hairline ~row 4 under the crowns,
    # 49,60,59 between 39,50,43). Under each crown the layer now holds the photo's own first 8 rows (solid, fading
    # out over the last 3), so the strip's crowns sit on the picture with nothing between them.
    under = (cal[-1] > .5).astype(float)
    for r in range(8):
        k = under * (a[r] < .5) * (1 if r < 5 else (8 - r) / 4)
        newer = k > t[BAND + r]
        im[BAND + r] = np.where(newer[:, None], photo[r] if r > 3 else im[BAND + r], im[BAND + r]); t[BAND + r] = np.maximum(t[BAND + r], k)
    al = Image.fromarray((np.clip(t, 0, 1) * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(.6))
    # v25: over the photo's trees (not its sky) the layer's edge is hard: the painter lays sky under the whole piece, so a
    # half-clear edge there showed the sky's colour (a bluish hairline under the crowns). Cutting the sky first in the
    # JS instead broke the rim layer (thick outline along the treeline at night, 12-18) - reverted.
    an = np.asarray(al, float); hard = np.zeros_like(an, bool); hard[BAND:] = a < .5
    an = np.where(hard, np.where(an > 127, 255, 0), an); al = Image.fromarray(an.astype(np.uint8))
    rgba = Image.fromarray((im * 255).astype(np.uint8)).convert("RGBA"); rgba.putalpha(al)
    rgba.save(f"layers/{out}.webp", quality=88, method=6)
    chk = Image.new("RGBA", rgba.size, (255, 0, 255, 255)); chk.alpha_composite(rgba); chk.convert("RGB").save(f"layers/check-{out}.png")


a, pm = sky_mask_photo()
layer("sky/summer-11.png", "base-1217.webp", "sky-trees", a, pm)
layer("sky/winter-11.png", "winter-1217.webp", "sky-trees-winter", a, pm)
mask = np.ones((BAND + PH, 1536)); mask[BAND:] = pm
mk = Image.new("RGBA", (1536, BAND + PH), (255, 255, 255, 0)); mk.putalpha(Image.fromarray((mask * 255).astype(np.uint8)))
mk.save("layers/sky-mask.png")   # alpha = sky (canvas destination-in reads alpha; the first L-mode mask masked nothing)
# rim: the photo's leaf edges next to the sky (old bright sky in them); the page lays the sky over this band with
# mix-blend-mode darken, so a bright edge pixel drops to the sky colour and a leaf (darker) stays as it is
sk = np.asarray(Image.open("skypack-1217.png").convert("RGB"))[:PH, :, 0] > 110
rim = Image.fromarray((sk * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(13)).filter(ImageFilter.GaussianBlur(1.5))
rk = Image.new("RGBA", (1536, PH), (255, 255, 255, 0)); rk.putalpha(rim); rk.save("layers/sky-rim.png")
print("ok", BAND + PH)
