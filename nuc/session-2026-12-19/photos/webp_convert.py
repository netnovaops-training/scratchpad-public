"""webp_convert.py (2026-12-19): convert Jason's Synology Photos JPGs to WebP in verified batches.

Ticket P2-OPS-photos-convert-nas-photos-webp-videos. Runs on the PC with the STAG venv python
(Pillow 13, WebP). Library = \\\\192.168.1.68\\home\\Photos (Synology Photos personal space, jay's SMB).

Per photo:
  1. only JPGs that STAG already tagged (<photo>.jpg.xmp) and whose tags show NO person/animal
     (those wait for face naming in PhotoPrism);
  2. pixels rotated per EXIF, Orientation set to 1 (WebP viewers may ignore the flag);
     EXIF (date, camera, GPS), ICC profile and STAG keywords (XMP dc:subject) written into the WebP;
     WebP gets the original's modified time;
  3. verify: decodes, same size, same DateTimeOriginal, GPS kept if present, PSNR >= MIN_PSNR on a
     downscaled copy, and smaller than the original (else the WebP is deleted and the JPG kept);
  4. original + its .xmp moved to \\\\192.168.1.68\\home\\_originals-holding\\Photos\\<same path>
     (outside Synology Photos; never #recycle, which DSM empties Mon+Thu);
  5. one manifest row per photo (M:\\photo-convert\\manifest.csv), report every 1,000 converted.

Usage: python webp_convert.py --limit 200 [--dry-run] [--folder 2018]
Undo one photo: move the original (and .xmp) back from _originals-holding, delete the .webp.
"""
import argparse, csv, datetime, json, math, os, re, shutil, sys, threading, time
from io import BytesIO
from xml.sax.saxutils import escape

from PIL import Image, ImageOps

LIB = r"\\192.168.1.68\home\Photos"
HOLD = r"\\192.168.1.68\home\_originals-holding\Photos"
WORK = r"M:\photo-convert"
MANIFEST = os.path.join(WORK, "manifest.csv")
STOP = os.path.join(WORK, "STOP-convert")
QUALITY, MIN_PSNR = 85, 32.0
METHOD = 4          # 12-23: was 6 (slowest); see encode()
SKIP_TAGS = {  # people and animals wait for face naming (Jason, 2026-12-19)
    "person", "people", "man", "woman", "boy", "girl", "child", "kid", "baby", "toddler", "teen", "bride",
    "groom", "couple", "crowd", "family", "face", "selfie", "portrait", "smile", "laugh", "hug", "kiss",
    "hand", "finger", "foot", "leg", "arm", "head", "hair", "player", "swimmer", "athlete", "student",
    "dancer", "soldier", "audience", "spectator", "rider", "skier", "surfer", "worker", "chef", "nurse",
    "doctor", "police", "musician", "singer", "actor", "model", "lady", "gentleman", "beard", "pose",
    "animal", "pet", "cat", "kitten", "tabby", "dog", "puppy", "bird", "horse", "cow", "sheep", "goat",
    "pig", "chicken", "duck", "goose", "fish", "rabbit", "squirrel", "deer", "bear", "lion", "tiger",
    "elephant", "monkey", "turtle", "frog", "snake", "lizard", "insect", "butterfly", "bee", "spider",
    "parrot", "pigeon", "seagull", "owl", "eagle", "hamster", "mouse", "rat", "guinea pig", "fox",
}
# Phototag link (2026-12-21, design approved by Jason): Phototag's writer rewrites these lists every few seconds.
PT_DATA = r"M:\phototag\data"
PT_MAX_AGE = 300   # pending list older than 5 min = Phototag writer down: convert nothing (it may be mid-write)
EXIFTOOL = r"M:\tools\exiftool\exiftool.exe"
FIELDS = ["time", "rel", "status", "orig_bytes", "webp_bytes", "psnr", "date", "gps", "tags", "note"]


def tags_of(xmp_path):
    try:
        t = open(xmp_path, encoding="utf-8", errors="ignore").read()
    except OSError:   # moved by another job between listing and reading
        return []
    m = re.search(r"<dc:subject>(.*?)</dc:subject>", t, re.S)
    return [x for x in re.findall(r"<rdf:li>(.*?)</rdf:li>", m.group(1))] if m else []


def _rel(x):
    return x.replace("/", os.sep).strip(os.sep)


class PhototagStale(Exception):
    """Phototag's pending list is missing or stale: stop everything (fail closed)."""


def load_phototag():
    """Read Phototag's lists. Raises PhototagStale if the pending list is missing or stale (fail closed).
    12-23 security review: was sys.exit(3), which in the laptop thread stopped only that thread."""
    pend = os.path.join(PT_DATA, "pending_paths.txt")
    if not os.path.exists(pend) or time.time() - os.path.getmtime(pend) > PT_MAX_AGE:
        print(json.dumps(dict(refused_stale_list=pend)), flush=True)
        raise PhototagStale(pend)
    pending = {_rel(l.strip()) for l in open(pend, encoding="utf-8") if l.strip() and not l.startswith("#")}
    conv = {}
    cp = os.path.join(PT_DATA, "convertible_paths.txt")
    if os.path.exists(cp):
        for l in open(cp, encoding="utf-8"):
            if l.startswith("#") or "\t" not in l:
                continue
            r, size, mtime = l.rstrip("\n").split("\t")
            conv[_rel(r)] = (int(size), int(float(mtime)))
    return pending, conv


def candidates(folder, done, pt):
    """2026-12-23 (test: CPU 16%, NAS 9 MB/s, the search was the bottleneck): one directory listing per folder
    instead of an exists() round trip per photo, and the .xmp tag files of a folder read 16 at a time."""
    from concurrent.futures import ThreadPoolExecutor
    root = os.path.join(LIB, folder) if folder else LIB
    with ThreadPoolExecutor(16) as tp:
        for cur, dirs, files in os.walk(root):
            dirs[:] = sorted(d for d in dirs if not d.startswith(("@", "#", ".")))
            names = set(files)
            todo = []
            for f in sorted(files):
                if not f.lower().endswith((".jpg", ".jpeg", ".png")):   # 12-20 Jason: PNGs too (no transparency needed)
                    continue
                p = os.path.join(cur, f)
                rel = os.path.relpath(p, LIB)
                if rel in done or f + ".xmp" not in names:
                    continue
                todo.append((p, rel))
            for (p, rel), raw in zip(todo, tp.map(lambda x: tags_of(x[0] + ".xmp"), todo)):
                pending, conv = pt
                if rel in pending:   # Phototag is writing names into it right now
                    continue
                tags = [t for t in raw if t != "st"]
                if not tags:
                    continue
                people = bool(SKIP_TAGS & set(tags))
                if people:   # people/animal photo: only once every face/pet is decided in Phototag, and unchanged since
                    try:
                        st = os.stat(p)
                    except OSError:
                        continue
                    if conv.get(rel) != (st.st_size, int(st.st_mtime)):
                        continue
                yield p, rel, tags, people


def xmp_packet(tags):
    lis = "".join(f"<rdf:li>{escape(t)}</rdf:li>" for t in tags)
    return ('<?xpacket begin="\ufeff" id="W5M0MpCehiHzreSzNTczkc9d"?>'
            '<x:xmpmeta xmlns:x="adobe:ns:meta/"><rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#">'
            '<rdf:Description rdf:about="" xmlns:dc="http://purl.org/dc/elements/1.1/">'
            f"<dc:subject><rdf:Bag>{lis}</rdf:Bag></dc:subject></rdf:Description></rdf:RDF></x:xmpmeta>"
            '<?xpacket end="w"?>').encode("utf-8")


def psnr(a, b):
    """PSNR on a 512-px-wide copy, every 7th byte (same sample and cut as 12-19). 12-23: numpy when present
    (the plain-Python loop cost ~0.1 s a photo); same math, so MIN_PSNR keeps its meaning."""
    a = a.convert("RGB").resize((512, int(512 * a.height / a.width) or 1))
    b = b.convert("RGB").resize(a.size)
    try:
        import numpy as np
        da = np.frombuffer(a.tobytes(), np.uint8)[::7].astype(np.int32)
        db = np.frombuffer(b.tobytes(), np.uint8)[::7].astype(np.int32)
        mse = float(((da - db) ** 2).mean()) if len(da) else 0.0
    except ImportError:
        da, db = a.tobytes(), b.tobytes()
        mse = sum((x - y) ** 2 for x, y in zip(da[::7], db[::7])) / max(1, len(da[::7]))
    return 99.0 if mse == 0 else 10 * math.log10(255 ** 2 / mse)


def exif_facts(exif):
    sub = exif.get_ifd(0x8769)
    gps = exif.get_ifd(0x8825)
    return sub.get(0x9003) or exif.get(0x0132), bool(gps)


def exif_json(path, *tags):
    import subprocess
    out = subprocess.run([EXIFTOOL, "-j", "-struct", "-m", *tags, path], capture_output=True, timeout=60,
                         stdin=subprocess.DEVNULL)
    return (json.loads(out.stdout or b"[{}]") or [{}])[0]


def region_names(path):
    ri = exif_json(path, "-XMP-mwg-rs:RegionInfo").get("RegionInfo") or {}
    return sorted(str(r.get("Name", "")) for r in ri.get("RegionList", []) or [])


def copy_regions(src, dst):
    """Copy Phototag's face/pet regions (XMP-mwg-rs) into the WebP; return the problem or ''."""
    import subprocess
    want = region_names(src)
    if not want:
        return ""
    subprocess.run([EXIFTOOL, "-m", "-P", "-overwrite_original", "-tagsFromFile", src, "-XMP-mwg-rs:RegionInfo", dst],
                   capture_output=True, timeout=60, stdin=subprocess.DEVNULL)
    return "" if region_names(dst) == want else "regions not copied"


def encode(p, tags):
    """CPU half (2026-12-23 split, Jason: "make it efficient ... my laptop can help"): JPG/PNG -> verified WebP bytes
    in memory. Touches no NAS file, so it runs the same on the PC workers and on the laptop. Returns (bytes, row,
    problems, (w, h)); problems non-empty = keep the JPG."""
    # 12-20: "with" closes the file. Nikon DSCN JPEGs open as multi-frame MPO, which Pillow keeps open after load();
    # on Windows that open handle made the later move fail ("original locked", 54 of batch B). exif_transpose copies.
    with Image.open(p) as src:
        src.load()
        exif = src.getexif()
        date, has_gps = exif_facts(exif)
        icc = src.info.get("icc_profile")
        img = ImageOps.exif_transpose(src)
    exif[0x0112] = 1
    if img.mode not in ("RGB", "L"):
        img = img.convert("RGB")
    buf = BytesIO()
    # 12-23: method 6 -> METHOD (4): ~2-3x faster encode, files ~1-3% bigger; "not smaller" check still guards
    img.save(buf, "WEBP", quality=QUALITY, method=METHOD, exif=exif.tobytes(), icc_profile=icc, xmp=xmp_packet(tags))
    obytes, wbytes = os.path.getsize(p), buf.tell()
    chk = Image.open(BytesIO(buf.getvalue()))
    chk.load()
    cdate, cgps = exif_facts(chk.getexif())
    q = psnr(img, chk)
    problems = []
    if chk.size != img.size: problems.append("size changed")
    if date and cdate != date: problems.append("date lost")
    if has_gps and not cgps: problems.append("gps lost")
    if q < MIN_PSNR: problems.append(f"psnr {q:.1f}")
    if wbytes >= obytes: problems.append("not smaller")
    row = dict(orig_bytes=obytes, webp_bytes=wbytes, psnr=f"{q:.1f}", date=str(date or ""), gps=int(has_gps),
               tags=" ".join(tags))
    return buf.getvalue(), row, problems, img.size


def verify_webp(orig, data):
    """12-23 security review: re-check a WebP made on the laptop against the PC's own copy of the original
    (decode as WebP only, same size as the rotated original, date, GPS, PSNR, smaller). Returns (row, size, problems)."""
    with Image.open(orig) as src:
        src.load()
        exif = src.getexif()
        date, has_gps = exif_facts(exif)
        img = ImageOps.exif_transpose(src)
    if img.mode not in ("RGB", "L"):
        img = img.convert("RGB")
    chk = Image.open(BytesIO(data), formats=["WEBP"])
    chk.load()
    cdate, cgps = exif_facts(chk.getexif())
    q = psnr(img, chk)
    obytes, wbytes = os.path.getsize(orig), len(data)
    problems = []
    if chk.size != img.size: problems.append("size changed")
    if date and cdate != date: problems.append("date lost")
    if has_gps and not cgps: problems.append("gps lost")
    if q < MIN_PSNR: problems.append(f"psnr {q:.1f}")
    if wbytes >= obytes: problems.append("not smaller")
    row = dict(orig_bytes=obytes, webp_bytes=wbytes, psnr=f"{q:.1f}", date=str(date or ""), gps=int(has_gps))
    return row, img.size, problems


def full_tags(p, tags, people):
    """People/animal photos also keep the names Phototag wrote into the JPG (read on the PC, before encode)."""
    if not people:
        return list(tags)
    emb = exif_json(p, "-XMP-dc:Subject").get("Subject") or []
    emb = [emb] if isinstance(emb, str) else emb
    return list(dict.fromkeys(list(tags) + [str(t) for t in emb]))


def commit(p, rel, data, row, size, people, expect=None):
    """NAS half, PC only: write the WebP next to the JPG, copy face regions, read back, move the original to holding.
    expect=(bytes, mtime) of the JPG when it was encoded elsewhere: a JPG changed since then is kept (re-done later)."""
    out = os.path.splitext(p)[0] + ".webp"
    if os.path.exists(out):
        return dict(row, status="skip", note="webp already exists")
    st = os.stat(p)
    if expect and (st.st_size, int(st.st_mtime)) != expect:
        return dict(row, status="error", note="changed while away")
    wbytes = len(data)
    tmp = out + ".part"
    with open(tmp, "wb") as f:
        f.write(data)
    if people:
        bad = copy_regions(p, tmp)
        if bad:
            os.remove(tmp)
            return dict(row, status="kept-jpg", note=bad)
        wbytes = os.path.getsize(tmp)
        row["webp_bytes"] = wbytes
    os.utime(tmp, (st.st_atime, st.st_mtime))
    os.replace(tmp, out)
    with Image.open(out) as again:  # read back from the NAS before touching the original
        again.load()
        back_size = again.size
    if back_size != tuple(size) or os.path.getsize(out) != wbytes:
        os.remove(out)
        return dict(row, status="kept-jpg", note="read-back mismatch")
    dest = os.path.join(HOLD, rel)
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    # 12-20 batch: 17 moves hit PermissionError while the NAS (indexer/STAG) briefly held the JPG, leaving JPG + WebP
    # side by side. A retry 30 s later worked, so: retry, and if it still fails remove the WebP (never a duplicate).
    for wait in (5, 15, 30, 0):
        try:
            shutil.move(p, dest)
            break
        except PermissionError:
            if not wait:
                os.remove(out)
                return dict(row, status="kept-jpg", note="original locked, WebP removed")
            time.sleep(wait)
    if os.path.exists(p + ".xmp"):
        shutil.move(p + ".xmp", dest + ".xmp")
    return dict(row, status="converted")


def convert_one(p, rel, tags, dry, people=False):
    """Whole photo on this PC (worker process): encode + commit."""
    if os.path.exists(os.path.splitext(p)[0] + ".webp"):
        return dict(status="skip", note="webp already exists")
    tags = full_tags(p, tags, people)
    data, row, problems, size = encode(p, tags)
    if problems:
        return dict(row, status="kept-jpg", note="; ".join(problems))
    if dry:
        return dict(row, status="dry-run")
    return commit(p, rel, data, row, size, people)


def _work(job):
    """Pool entry point: one bad file never stops the batch."""
    p, rel, tags, dry, people = job
    try:
        return rel, convert_one(p, rel, tags, dry, people)
    except Exception as e:
        return rel, dict(status="error", note=type(e).__name__)


class Taker:
    """One shared, locked queue of photos for the PC workers and the laptop lane (2026-12-23). Counts against
    --limit, refreshes Phototag's lists every 50 photos (a stopped writer stops the run: load_phototag exits 3)."""

    def __init__(self, folder, done, limit):
        self.pt = load_phototag()
        self.it = candidates(folder, done, self.pt)
        self.limit, self.n = limit, 0
        self.lock = threading.Lock()
        self.stopped = False   # set once Phototag looks down: every thread gets None from then on

    def one(self):
        with self.lock:
            # 12-23: graceful stop: create M:\photo-convert\STOP-convert; jobs in flight finish, nothing new starts
            if self.stopped or os.path.exists(STOP):
                return None
            while self.n < self.limit:
                item = next(self.it, None)
                if item is None:
                    return None
                self.n += 1
                if self.n % 50 == 0:
                    try:
                        new_p, new_c = load_phototag()
                    except PhototagStale:
                        self.stopped = True
                        return None
                    self.pt[0].clear(); self.pt[1].clear()
                    self.pt[0].update(new_p); self.pt[1].update(new_c)
                    if item[1] in self.pt[0]:
                        continue
                return item
            return None

    def take_bytes(self, max_bytes):
        """Photos until about max_bytes (the laptop's 100 MB "series", Jason 12-23)."""
        out, size = [], 0
        while size < max_bytes:
            item = self.one()
            if item is None:
                break
            out.append(item)
            size += os.path.getsize(item[0])
        return out


def main():
    # 12-23: stdout is a cp1252 file under run_all; "Rihanna - ディスタービア.jpg" crashed the print (and the batch)
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    from concurrent.futures import FIRST_COMPLETED, ProcessPoolExecutor, wait
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=200)
    ap.add_argument("--folder", default="")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--workers", type=int, default=4, help="PC encode processes (~0.4 GB RAM each)")
    ap.add_argument("--laptop", action="store_true", help="also stream ~100 MB series to the laptop (laptop_lane.py)")
    ap.add_argument("--batch-mb", type=int, default=100)
    a = ap.parse_args()
    os.makedirs(WORK, exist_ok=True)
    done = set()
    if os.path.exists(MANIFEST):
        # 12-20: "original locked" rows were the open-file bug (fixed above), so those photos are tried again
        done = {r["rel"] for r in csv.DictReader(open(MANIFEST, encoding="utf-8")) if r["note"] != "original locked, WebP removed"}
    new = not os.path.exists(MANIFEST)
    mf = open(MANIFEST, "a", newline="", encoding="utf-8")
    w = csv.DictWriter(mf, FIELDS)
    if new:
        w.writeheader()
    stats = dict(n=0, conv=0, saved=0)
    rec_lock = threading.Lock()
    t0 = time.time()

    def record(rel, r, lane):
        """Only this function writes the manifest (one writer, under a lock)."""
        with rec_lock:
            stats["n"] += 1
            r.update(time=datetime.datetime.now().isoformat(timespec="seconds"), rel=rel)
            if not a.dry_run:
                w.writerow({k: r.get(k, "") for k in FIELDS}); mf.flush()
            if r["status"] in ("converted", "dry-run"):
                stats["conv"] += 1; stats["saved"] += r["orig_bytes"] - r["webp_bytes"]
                if stats["conv"] % 1000 == 0:
                    print(f"REPORT {stats['conv']} converted, {stats['saved']/1e9:.2f} GB saved", flush=True)
            print(f"{stats['n']:5} {lane} {r['status']:9} {r.get('orig_bytes',0)/1e6:6.2f}->"
                  f"{(r.get('webp_bytes') or 0)/1e6:6.2f} MB psnr {r.get('psnr','')} {r.get('note','')} {rel}", flush=True)

    try:
        take = Taker(a.folder, done, a.limit)
    except PhototagStale:
        sys.exit(3)
    lane = None
    if a.laptop and not a.dry_run:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))   # -I drops the script folder
        import laptop_lane
        lane = threading.Thread(target=laptop_lane.run, args=(take, record, a.batch_mb), daemon=True)
        lane.start()
    with ProcessPoolExecutor(max_workers=a.workers) as ex:
        busy = set()
        while True:
            while len(busy) < a.workers * 2:
                item = take.one()
                if item is None:
                    break
                p, rel, tags, people = item
                busy.add(ex.submit(_work, (p, rel, tags, a.dry_run, people)))
            if not busy:
                break
            fin, busy = wait(busy, return_when=FIRST_COMPLETED)
            for f in fin:
                record(*f.result(), "pc")
    if lane:
        lane.join()
    if take.stopped:
        sys.exit(3)   # same exit code as before for "Phototag writer down"
    print(json.dumps(dict(looked_at=stats["n"], converted=stats["conv"], saved_gb=round(stats["saved"] / 1e9, 3),
                          minutes=round((time.time() - t0) / 60, 1), dry_run=a.dry_run)))


if __name__ == "__main__":
    main()
