"""sort_once.py (2026-12-20): one-time sort of what Novashare was holding (Jason: "sort out all the files").

Jason's answers 12-20: PDFs -> Paperless (Pima guide also on the Reader shelf); saved web pages deleted (never kept);
adult video -> Jellyfin Private (h264-convert makes it H.264); sound effects -> screensaver/sound-effects;
photos -> NAS Synology Photos as WebP (done on the PC, see photos_to_nas.py); plant-catalog pictures -> garden/photos.
Nothing is deleted here: everything that leaves goes to HOLD (literal path below), purged after 7 days by hand/cron.
Run on the NUC: python3 sort_once.py [--go]   (without --go it only prints the plan)
"""
import hashlib, pathlib, shutil, sys

# Two runs: "host" (sound effects, garden pictures, web pages) on the NUC, "box" (Paperless consume, Jellyfin Private,
# Reader) inside the intake container, which is the only thing that can write those Docker volumes.
BOX = "--box" in sys.argv
U = pathlib.Path("/srv/unsorted" if BOX else "/home/user/intake-unsorted")
P = U / ".pending/jason"
HOLD = (U / ".holding-2026-12-20") if BOX else pathlib.Path("/home/user/novashare-holding/2026-12-20")
CONSUME = pathlib.Path("/srv/consume")
READER = pathlib.Path("/srv/books/jason")
PRIVATE = pathlib.Path("/srv/media/private")
SFX = pathlib.Path("/mnt/vault/media/screensaver/sound-effects")
GARDEN = pathlib.Path("/mnt/vault/documents/shared/garden/photos")
GO = "--go" in sys.argv

# File names are NOT kept in this repo (security review 12-20: some are private). They are read at run time from
# names.local.json next to the script (never committed): {"web_pages": [...], "garden_pics": [...], "private_videos": [...]}
import json
_N = json.load(open(pathlib.Path(__file__).with_name("names.local.json"), encoding="utf-8"))
WEB_PAGES, GARDEN_PICS, PRIVATE_VIDEOS = _N["web_pages"], _N["garden_pics"], _N["private_videos"]
READER_TOO = ["2025-Pima-County-Family-Resource-Guide.pdf"]


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def same_exists(dest_dir, src):
    """A byte-identical file already in dest_dir (any name) = duplicate (Jason: no duplicates)."""
    if not dest_dir.exists():
        return None
    size, digest = src.stat().st_size, None
    for e in dest_dir.iterdir():
        if e.is_file() and e.stat().st_size == size:
            digest = digest or sha(src)
            if sha(e) == digest:
                return e.name
    return None


def hold(src):
    """Original (or a dropped file) out of Novashare into HOLD, with its .intake.json sidecar if any."""
    rel = src.relative_to(U)
    if GO:
        (HOLD / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(src), str(HOLD / rel))
        side = src.with_name(src.name + ".intake.json")
        if side.exists():
            shutil.move(str(side), str(HOLD / rel.with_name(rel.name + ".intake.json")))
        for side in (src.with_suffix(src.suffix + ".json"),):
            if side.exists():
                shutil.move(str(side), str(HOLD / rel.with_name(side.name)))


def place(src, dest_dir, keep_original=False):
    dup = same_exists(dest_dir, src)
    if dup:
        print(f"  duplicate of {dest_dir.name}/{dup}: not copied   {src.name}")
    else:
        print(f"  -> {dest_dir}   {src.name}")
        if GO:
            dest_dir.mkdir(parents=True, exist_ok=True)
            out = dest_dir / src.name
            if out.exists():
                out = dest_dir / f"{src.stem}-{sha(src)[:8]}{src.suffix}"
            shutil.copy2(src, out)
    if not keep_original:
        hold(src)


print("PLAN" if not GO else "DOING")
if not BOX:
  print("web pages: deleted (to holding)")
  for n in WEB_PAGES:
    if (U / n).exists():
        print("  x", n); hold(U / n)
if BOX:
  print("PDFs -> Paperless")
  pdfs = sorted(P.rglob("*.pdf")) + [U / "Get Started.pdf"]
  for f in pdfs:
    if not f.exists():
        continue
    if f.name in READER_TOO:
        place(f, READER, keep_original=True)
    place(f, CONSUME)
  print("adult video -> Jellyfin Private")
  for n in PRIVATE_VIDEOS:
    if (U / n).exists():
        place(U / n, PRIVATE)
else:
  print("sound effects -> screensaver/sound-effects")
  for f in sorted(U.glob("ES_*.mp3")):
    place(f, SFX)
  print("plant catalog pictures -> garden/photos")
  for n in GARDEN_PICS:
    if (U / n).exists():
        place(U / n, GARDEN)
left = sorted(f.name for f in U.iterdir() if f.is_file() and f.suffix.lower() in (".jpg", ".jpeg", ".png", ".mp4"))
print(f"left for the PC (photos + phone videos -> NAS Photos): {len(left)}")
