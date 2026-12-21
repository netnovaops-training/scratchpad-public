"""ai_art_webp.py - turn the AI library's PNG/JPG into WebP and delete the original once the WebP checks out (2026-12-18).

Ticket P2-OPS-ai-library-convert-webp-keep-transparency. Jason's rules (12-18):
  PLAIN   space / industrial / mechanical texture sets, contact and check sheets, kitchen and workout drawings, real
          photos: lossy WebP quality 80, longest side at most 2560 px, nothing extra.
  SCENE   AI scenery backgrounds (garden scenes, skies, Christmas, the screensaver set): lossy WebP quality 90; any
          transparency kept. (A solid alpha layer cannot be stored: WebP drops it. Cut-outs add real alpha later.)
  OBJECT  small garden layers (sprites, flowers, icons, cut-outs): LOSSLESS WebP with alpha (edges stay exact).
  A folder not in the table: PLAIN if the picture is opaque, OBJECT if it has transparency (never loses alpha).
Check before delete: the WebP is re-opened, its size matches (or is the 2560 cap), and alpha is present when required.
Runs in a throwaway container (the NUC host has no Pillow): see ai_art_webp.sh. Args: one or more folders to walk
(only their direct sub-folders that are named sets are touched; garden-live, audio, garden-video, inventory never).
Prints: converted / kept / failed counts and MB saved. Outcome: see the ticket.
"""
import os
import pathlib
import sys

from PIL import Image

PLAIN, SCENE, OBJECT = "plain", "scene", "object"
RULE = {
    "pc-cards": PLAIN, "pc-cards2": PLAIN, "pc-bg": PLAIN, "pc-sheets": PLAIN, "pc-2026-12-07": PLAIN,
    "renders": PLAIN, "cards": PLAIN, "garden-sheets": PLAIN, "kitchen-steps": PLAIN, "kitchen-foods": PLAIN,
    "workouts": PLAIN, "workouts-2026-12-17": PLAIN,
    "garden-scene": SCENE, "garden-scene-failed": SCENE, "garden-sky": SCENE, "garden-xmas": SCENE, "screensaver": SCENE,
    "garden-sprite": OBJECT, "garden-sprites": OBJECT, "garden-flower": OBJECT, "garden-icons": OBJECT,
    "home-icons": OBJECT,
}
NEVER = {"garden-live", "audio", "garden-video", "inventory"}
CAP = 2560


def has_alpha(im):
    if im.mode in ("RGBA", "LA", "PA") or (im.mode == "P" and "transparency" in im.info):
        a = im.convert("RGBA").getchannel("A")
        return a.getextrema()[0] < 255
    return False


def convert(p: pathlib.Path, rule: str) -> int:
    """Write p's WebP next to it, check it, delete p. Returns bytes saved (may be negative); raises on any problem."""
    im = Image.open(p); im.load()
    alpha = has_alpha(im)
    kind = rule or (OBJECT if alpha else PLAIN)
    out = p.with_suffix(".webp")
    if out.exists():
        out = p.with_name(p.stem + "-" + p.suffix[1:].lower() + ".webp")   # a WebP of the same name already there
    tmp = out.with_name("." + out.name + ".part")
    if kind == PLAIN and not alpha:
        im = im.convert("RGB")
        if max(im.size) > CAP:
            im.thumbnail((CAP, CAP), Image.LANCZOS)
        im.save(tmp, "WEBP", quality=80, method=5)
        need_alpha = False
    elif kind == OBJECT or (kind == PLAIN and alpha):
        im.convert("RGBA").save(tmp, "WEBP", lossless=True, quality=100, method=5, exact=True)
        need_alpha = True
    elif alpha:   # SCENE with see-through parts: keep them
        im.convert("RGBA").save(tmp, "WEBP", quality=90, alpha_quality=100, method=5)
        need_alpha = True
    else:   # SCENE, solid: high quality. 12-18: WebP drops an all-solid alpha layer (the encoder stores none), so an
        # "empty alpha" cannot be kept; a later cut-out adds real transparency to the WebP when a project needs it.
        im.convert("RGB").save(tmp, "WEBP", quality=90, method=5)
        need_alpha = False
    chk = Image.open(tmp); chk.load()
    ok_size = chk.size == im.size
    ok_alpha = (not need_alpha) or chk.mode == "RGBA"
    if not (ok_size and ok_alpha):
        tmp.unlink()
        raise ValueError(f"check failed size={chk.size} mode={chk.mode}")
    os.replace(tmp, out)
    os.utime(out, (p.stat().st_atime, p.stat().st_mtime))   # keep the date (the builder copies by time)
    saved = p.stat().st_size - out.stat().st_size
    p.unlink()
    return saved


def main(roots):
    n = kept = bad = 0
    saved = 0
    for root in map(pathlib.Path, roots):
        for d in sorted(x for x in root.iterdir() if x.is_dir() and x.name not in NEVER and not x.name.startswith(".")):
            for p in sorted(d.rglob("*")):
                if p.suffix.lower() not in (".png", ".jpg", ".jpeg") or not p.is_file() or "garden-live" in p.parts:
                    continue
                try:
                    saved += convert(p, RULE.get(d.name, ""))
                    n += 1
                except Exception as e:  # noqa: BLE001 -- keep the original, say which and why
                    bad += 1
                    print(f"KEPT {p}: {type(e).__name__}: {e}", flush=True)
    print(f"converted {n}, failed {bad}, saved {saved / 1048576:.1f} MB", flush=True)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
