"""grade_scan.py (2026-12-22): read every photo ONCE and store its raw features in M:\\photo-convert\\grades.db.

Ticket P2-UI-best-shots-photo-grades-f-look (blueprint S2-S4). Features, not grades: grade_finalize.py turns them
into parts, a 0-100 score, letters (calibrated percentiles, per subject), sets and tops, so tuning never needs a
second pass over 80,000 NAS files.
Per photo (one read of the bytes):
- sha256 (exact fingerprint) + dhash64 (look-alike fingerprint; Jason 12-22 "give it a unique value ... compare the
  hashing and eliminate duplicates"); reused from M:\\photo-convert\\dedup\\hash-cache.db when that file was already read.
- sharp_v: Laplacian variance on the grey image at 1024 px long side (same size for every photo, so comparable).
- light: mean, % clipped dark (<=8), % clipped bright (>=247), p99-p1 range, on 448 px grey.
- EXIF via Pillow (no exiftool on the PC): DateTimeOriginal -> taken, ISO, FNumber, ExposureTime, FocalLength,
  LensModel, Make, Model; px = full pixel count.
- CLIP ViT-L/14 embedding (fp16 on GPU when the sharing rule allows, else fp32 CPU) -> LAION aesthetic (0-10),
  subject zero-shot top-3, comedy and drama prompt scores. Embeddings saved in shards (clip-emb\\emb-NNNN.npy).
- a 400 px WebP thumbnail written straight into the gallery cache (so the gallery never reads the NAS for it).
Skips: ai-photos/ (Jason 12-21), Private share (not under Photos), NSFW-flagged (Falconsai >= 0.8 in tags.db ->
status not-graded reason nsfw), videos/raw (not-graded). Resumable: a file whose size+mtime match its row is skipped.
One run at a time (lock file with PID). NAS hiccup: retry 3x, after 20 straight failures sleep 60 s, give up after
10 min down. Read-only on photos: never writes, moves or deletes a photo.
Usage: M:\\tools\\stag-venv\\Scripts\\python.exe -I grade_scan.py [--limit N] [--only-list FILE] [--db PATH]
"""
import argparse, concurrent.futures as cf, hashlib, io, json, os, queue, sqlite3, sys, threading, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from PIL import Image, ImageOps, ExifTags

import grade_common as gc

Image.MAX_IMAGE_PIXELS = 300_000_000
WORK = gc.WORK
DB = os.path.join(WORK, "grades.db")
EMB = os.path.join(WORK, "clip-emb")
THUMBS = os.path.join(WORK, "gallery-thumbs", "400")
CACHE = os.path.join(WORK, "dedup", "hash-cache.db")
LOCK = os.path.join(WORK, "grade-scan.lock")
LOGF = os.path.join(WORK, "grade-scan.log")
IMG_EXT = {".jpg", ".jpeg", ".png", ".webp", ".heic", ".heif", ".gif", ".bmp", ".tif", ".tiff"}
SKIP_EXT = {".xmp", ".mp4", ".mov", ".avi", ".mkv", ".3gp", ".m4v", ".wmv", ".mts", ".cr2", ".nef", ".arw", ".dng",
            ".db", ".ini", ".json", ".txt", ".thm", ".aae"}
SUBJECTS = {  # label -> CLIP prompt (Jason 12-21 "grades in all subjects ... just about everything I have")
    "portrait": "a portrait photo of one person", "group": "a group photo of family or friends",
    "selfie": "a selfie", "kids": "a photo of children or a baby", "dog": "a photo of a dog", "cat": "a photo of a cat",
    "animals": "a photo of an animal or bird", "garden": "a photo of a garden or plants", "flowers": "a close-up photo of flowers",
    "macro": "a macro close-up photo of a small object or insect", "landscape": "a landscape photo of nature scenery",
    "water": "a photo of the beach, sea, lake or river", "sky": "a photo of the sky, clouds or a sunset",
    "night": "a photo taken at night", "city": "a photo of a city street or buildings", "home": "a photo of a room inside a home",
    "food": "a photo of food or a meal", "cars": "a photo of a car or vehicle", "party": "a photo of a party, wedding or celebration",
    "sports": "a sports or action photo", "art": "a photo of art, crafts or a drawing", "documents": "a photo of a document, receipt or text",
    "screenshots": "a screenshot of a phone or computer screen", "memes": "a meme or graphic with text"}
COMEDY = ["a funny photo", "people laughing hard", "a silly face", "a hilarious moment", "a pet doing something funny"]
DRAMA = ["a dramatic photo", "an emotional moment", "a moody dramatic sky", "a striking cinematic scene",
         "a powerful candid moment"]
NEUTRAL = ["an ordinary photo", "a plain snapshot"]
VERSION = 2   # 2 (12-22): + sharp_tile. v1 rated clear-sky photos "blurry" (smooth sky = low global variance)

SCHEMA = """
CREATE TABLE IF NOT EXISTS feat (
  rel TEXT PRIMARY KEY, sha256 TEXT, size INTEGER, mtime REAL, status TEXT NOT NULL, reason TEXT,
  dhash TEXT, px INTEGER, w INTEGER, h INTEGER, taken REAL, exif_json TEXT,
  sharp_v REAL, sharp_tile REAL, light_json TEXT, aesthetic REAL, subjects_json TEXT, comedy REAL, drama REAL,
  emb_shard INTEGER, emb_row INTEGER, version INTEGER, ts REAL);
CREATE INDEX IF NOT EXISTS feat_sha ON feat(sha256);
CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT);
"""


def log(msg):
    line = time.strftime("%Y-%m-%dT%H:%M:%S ") + msg
    print(line, flush=True)
    with open(LOGF, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def take_lock():
    if os.path.exists(LOCK):
        try:
            pid = int(open(LOCK).read().strip() or 0)
            import ctypes
            h = ctypes.windll.kernel32.OpenProcess(0x1000, False, pid)
            if h:
                ctypes.windll.kernel32.CloseHandle(h)
                log(f"another scan is running (pid {pid}); exit 3")
                sys.exit(3)
        except ValueError:
            pass
    open(LOCK, "w").write(str(os.getpid()))


def walk():
    """All photo files under the Photos share, as rel paths with forward slashes (ai-photos/ excluded)."""
    out = []
    for d, dirs, files in os.walk(gc.PHOTOS):
        rd = os.path.relpath(d, gc.PHOTOS).replace(os.sep, "/")
        if rd == ".":
            dirs[:] = [x for x in dirs if x.lower() not in ("ai-photos", "#recycle", "@eadir", "_safe")]
        dirs[:] = [x for x in dirs if not x.startswith(("@", "#", "."))]
        for f in files:
            ext = os.path.splitext(f)[1].lower()
            if ext in IMG_EXT:
                out.append(f if rd == "." else f"{rd}/{f}")
    return sorted(out)


def dhash(im):
    g = ImageOps.exif_transpose(im).convert("L").resize((9, 8), Image.Resampling.LANCZOS)
    px = np.asarray(g, dtype=np.int16)
    bits = (px[:, :-1] > px[:, 1:]).flatten()
    v = 0
    for b in bits:
        v = (v << 1) | int(b)
    return str(v)


EXIF_KEYS = {"DateTimeOriginal", "ISOSpeedRatings", "PhotographicSensitivity", "FNumber", "ExposureTime", "FocalLength",
             "LensModel", "Make", "Model"}


def exif_of(im):
    out = {}
    try:
        ex = im.getexif()
        merged = dict(ex)
        try:
            merged.update(ex.get_ifd(0x8769))
        except Exception:
            pass
        for k, v in merged.items():
            name = ExifTags.TAGS.get(k)
            if name in EXIF_KEYS:
                if isinstance(v, bytes):
                    continue
                try:
                    v = float(v) if hasattr(v, "numerator") else v
                except Exception:
                    v = str(v)
                out[name] = v if isinstance(v, (int, float)) else str(v).strip("\x00 ")[:80]
    except Exception:
        pass
    taken = None
    s = out.get("DateTimeOriginal")
    if isinstance(s, str) and len(s) >= 19 and s[:4].isdigit() and s[:4] != "0000":
        try:
            taken = time.mktime(time.strptime(s[:19], "%Y:%m:%d %H:%M:%S"))
        except ValueError:
            taken = None
    return out, taken


def laplace_var(grey):
    a = grey.astype(np.float32)
    lap = a[1:-1, :-2] + a[1:-1, 2:] + a[:-2, 1:-1] + a[2:, 1:-1] - 4 * a[1:-1, 1:-1]
    return float(lap.var())


def tile_sharp(grey, n=4):
    """Laplacian variance of the SHARPEST of n x n tiles: in-focus clouds, a face or a flower keep a photo sharp even
    when most of the frame is smooth sky or bokeh; a truly blurry photo has no sharp tile."""
    h, w = grey.shape
    best = 0.0
    for i in range(n):
        for j in range(n):
            t = grey[i * h // n:(i + 1) * h // n, j * w // n:(j + 1) * w // n]
            if t.shape[0] > 8 and t.shape[1] > 8:
                best = max(best, laplace_var(t))
    return best


def light_of(grey):
    a = np.asarray(grey, dtype=np.uint8).ravel()
    p1, p99 = np.percentile(a, [1, 99])
    return {"mean": round(float(a.mean()), 1), "clipL": round(float((a <= 8).mean()), 4),
            "clipH": round(float((a >= 247).mean()), 4), "rng": round(float(p99 - p1), 1)}


def read_one(rel, cache):
    """Everything except CLIP, for one file. Runs in a reader thread. Returns dict (status ok|error)."""
    p = os.path.join(gc.PHOTOS, rel.replace("/", os.sep))
    st = os.stat(p)
    for attempt in range(3):
        try:
            data = open(p, "rb").read()
            break
        except OSError:
            if attempt == 2:
                raise
            time.sleep(2)
    sha = hashlib.sha256(data).hexdigest()
    im = Image.open(io.BytesIO(data))
    w0, h0 = im.size
    ex, taken = exif_of(im)
    cached = cache.get(rel)
    dh = cached[1] if cached and cached[0] == sha else None
    im.draft("RGB", (1024, 1024))
    im = ImageOps.exif_transpose(im).convert("RGB")
    if dh is None:
        dh = dhash(im)
    big = im.copy()
    big.thumbnail((1024, 1024))
    g_big = np.asarray(big.convert("L"))
    sharp = laplace_var(g_big)
    sharp_t = tile_sharp(g_big)
    small = im.copy()
    small.thumbnail((448, 448))
    light = light_of(small.convert("L"))
    tpath = os.path.join(THUMBS, sha[:2], sha + ".webp")
    if not os.path.exists(tpath):
        t = im.copy()
        t.thumbnail((400, 400))
        os.makedirs(os.path.dirname(tpath), exist_ok=True)
        buf = io.BytesIO()
        t.save(buf, "WEBP", quality=78)
        with open(tpath, "wb") as f:
            f.write(buf.getvalue())
    clip_in = small.copy()
    return dict(rel=rel, sha256=sha, size=st.st_size, mtime=st.st_mtime, status="ok", reason=None, dhash=dh,
                px=w0 * h0, w=w0, h=h0, taken=taken, exif_json=json.dumps(ex), sharp_v=round(sharp, 2),
                sharp_tile=round(sharp_t, 2),
                light_json=json.dumps(light), clip=clip_in)


class Shards:
    """Append-only embedding shards of 5,000 rows (float16, L2-normed). Rows never rewritten."""

    def __init__(self):
        os.makedirs(EMB, exist_ok=True)
        done = sorted(int(f[4:8]) for f in os.listdir(EMB) if f.startswith("emb-") and f.endswith(".npy"))
        self.n = (done[-1] + 1) if done else 0
        self.buf, self.shas = [], []

    def add(self, emb, sha):
        self.buf.append(emb.astype(np.float16)); self.shas.append(sha)
        row = len(self.buf) - 1
        shard = self.n
        if len(self.buf) == 5000:
            self.flush()
        return shard, row

    def flush(self):
        if not self.buf:
            return
        np.save(os.path.join(EMB, f"emb-{self.n:04d}.npy"), np.stack(self.buf))
        open(os.path.join(EMB, f"emb-{self.n:04d}.sha.txt"), "w").write("\n".join(self.shas))
        self.n += 1
        self.buf, self.shas = [], []


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--only-list", help="file with rel paths (one per line): scan only these (sample50 / calib)")
    ap.add_argument("--db", default=DB)
    ap.add_argument("--readers", type=int, default=8)
    a = ap.parse_args()
    take_lock()
    try:
        run(a)
    finally:
        if os.path.exists(LOCK) and open(LOCK).read().strip() == str(os.getpid()):
            os.remove(LOCK)


def run(a):
    con = sqlite3.connect(a.db, timeout=60, isolation_level=None)   # explicit BEGIN/COMMIT in write()
    con.execute("PRAGMA journal_mode=WAL")
    con.executescript(SCHEMA)
    if "sharp_tile" not in {r[1] for r in con.execute("PRAGMA table_info(feat)")}:
        con.execute("ALTER TABLE feat ADD COLUMN sharp_tile REAL")
    con.execute("INSERT OR REPLACE INTO meta VALUES ('version', ?)", (str(VERSION),))
    if a.only_list:
        rels = [l.strip() for l in open(a.only_list, encoding="utf-8") if l.strip()]
    else:
        listf = os.path.join(WORK, "grade-files.txt")
        if os.path.exists(listf) and time.time() - os.path.getmtime(listf) < 6 * 3600:
            rels = [l.strip() for l in open(listf, encoding="utf-8") if l.strip()]
        else:
            t0 = time.time()
            rels = walk()
            open(listf, "w", encoding="utf-8").write("\n".join(rels))
            log(f"walked Photos share: {len(rels)} image files in {round(time.time() - t0)} s")
    have = {r: (s, m) for r, s, m in con.execute("SELECT rel, size, mtime FROM feat WHERE version=?", (VERSION,))}
    todo = []
    for rel in rels:
        if rel in have:
            try:
                st = os.stat(os.path.join(gc.PHOTOS, rel.replace("/", os.sep)))
                if (st.st_size, st.st_mtime) == have[rel]:
                    continue
            except OSError:
                continue
        todo.append(rel)
    if a.limit:
        todo = todo[:a.limit]
    log(f"{len(rels)} files, {len(have)} already done, {len(todo)} to scan")
    cache = {}
    if os.path.exists(CACHE):
        cache = {r: (s, d) for r, s, d in sqlite3.connect(f"file:{CACHE}?mode=ro", uri=True).execute(
            "SELECT rel, sha, dh FROM f")}
    nsfw = set()
    tags = sqlite3.connect("file:D:/tools/stag/tags.db?mode=ro", uri=True)
    for (h,) in tags.execute("SELECT sha256 FROM tags WHERE model LIKE 'Falconsai%' AND tag='nsfw' AND score>=0.8"):
        nsfw.add(h)
    device, batch = gc.pick_device()
    log(f"device {device}, batch {batch}, free VRAM {gc.free_vram_mb()} MiB, nsfw-flagged shas {len(nsfw)}")
    sc = gc.Scorer(device)
    labels = list(SUBJECTS)
    T_sub = sc.embed_text([SUBJECTS[k] for k in labels])
    T_com, T_dra, T_neu = sc.embed_text(COMEDY), sc.embed_text(DRAMA), sc.embed_text(NEUTRAL)
    shards = Shards()
    q, pending, done, errs, t0, down = queue.Queue(maxsize=256), [], 0, 0, time.time(), 0

    def write(rows):
        con.execute("BEGIN")
        con.executemany(
            "INSERT OR REPLACE INTO feat(rel, sha256, size, mtime, status, reason, dhash, px, w, h, taken, exif_json, "
            "sharp_v, sharp_tile, light_json, aesthetic, subjects_json, comedy, drama, emb_shard, emb_row, version, ts) "
            "VALUES (:rel,:sha256,:size,:mtime,:status,:reason,:dhash,:px,:w,:h,:taken,:exif_json,:sharp_v,:sharp_tile,"
            ":light_json,:aesthetic,:subjects_json,:comedy,:drama,:emb_shard,:emb_row,:version,:ts)", rows)
        con.execute("COMMIT")

    def flush_batch():
        nonlocal done
        if not pending:
            return
        imgs = [p.pop("clip") for p in pending]
        try:
            E = sc.embed(imgs)
        except RuntimeError as e:          # CUDA OOM: this batch on CPU instead
            log(f"embed failed on {sc.device} ({type(e).__name__}); retrying batch on CPU")
            cpu = gc.Scorer("cpu")
            E = cpu.embed(imgs)
            cpu.free()
        aes = sc.aesthetic(E)
        S = E @ T_sub.T * 100
        S = np.exp(S - S.max(1, keepdims=True)); S /= S.sum(1, keepdims=True)

        def mood(T):
            z = np.concatenate([E @ T.T, E @ T_neu.T], 1) * 100
            z = np.exp(z - z.max(1, keepdims=True)); z /= z.sum(1, keepdims=True)
            return z[:, :len(T)].sum(1)
        com, dra = mood(T_com), mood(T_dra)
        rows = []
        for k, p in enumerate(pending):
            top = np.argsort(-S[k])[:3]
            shard, row = shards.add(E[k], p["sha256"])
            p.update(aesthetic=round(float(aes[k]), 3), comedy=round(float(com[k]), 3), drama=round(float(dra[k]), 3),
                     subjects_json=json.dumps([[labels[i], round(float(S[k, i]), 3)] for i in top]),
                     emb_shard=shard, emb_row=row, version=VERSION, ts=time.time())
            rows.append(p)
        write(rows)
        done += len(rows)
        pending.clear()

    def producer():
        with cf.ThreadPoolExecutor(a.readers) as ex:
            futs = {}
            it = iter(todo)
            for rel in it:
                futs[ex.submit(read_one, rel, cache)] = rel
                if len(futs) >= a.readers * 4:
                    break
            while futs:
                fin, _ = cf.wait(futs, return_when=cf.FIRST_COMPLETED)
                for f in fin:
                    rel = futs.pop(f)
                    try:
                        q.put(f.result())
                    except Exception as e:
                        q.put({"rel": rel, "error": f"{type(e).__name__}: {e}"[:200]})
                    nxt = next(it, None)
                    if nxt is not None:
                        futs[ex.submit(read_one, nxt, cache)] = nxt
        q.put(None)

    threading.Thread(target=producer, daemon=True).start()
    seen = 0
    while True:
        item = q.get()
        if item is None:
            break
        seen += 1
        if "error" in item:
            errs += 1; down += 1
            write([dict(rel=item["rel"], sha256=None, size=None, mtime=None, status="error", reason=item["error"],
                        dhash=None, px=None, w=None, h=None, taken=None, exif_json=None, sharp_v=None, sharp_tile=None,
                        light_json=None,
                        aesthetic=None, subjects_json=None, comedy=None, drama=None, emb_shard=None, emb_row=None,
                        version=VERSION, ts=time.time())])
            if down >= 20:
                log("20 failures in a row: NAS down? sleeping 60 s")
                time.sleep(60)
                if down >= 200:
                    log("NAS down for 10 min: stopping (re-run resumes)")
                    break
            continue
        down = 0
        if item["sha256"] in nsfw:
            item.pop("clip", None)
            item.update(status="not-graded", reason="nsfw", aesthetic=None, subjects_json=None, comedy=None, drama=None,
                        emb_shard=None, emb_row=None, version=VERSION, ts=time.time())
            write([item]); continue
        pending.append(item)
        if len(pending) >= batch:
            flush_batch()
        if seen % 500 == 0:
            rate = seen / (time.time() - t0)
            log(f"{seen}/{len(todo)} read, {done} embedded, {errs} errors, {rate:.2f}/s, device {sc.device}, "
                f"eta {round((len(todo) - seen) / max(rate, 0.01) / 3600, 1)} h")
        if seen % 2000 == 0:      # GPU sharing rule: re-check; switch device when the answer changes
            dev, b2 = gc.pick_device()
            if dev != sc.device:
                flush_batch()
                log(f"switching {sc.device} -> {dev} (batch {b2})")
                sc.free(); sc = gc.Scorer(dev)
            batch = b2
    flush_batch()
    shards.flush()
    sc.free()
    log(f"done: {seen} read, {done} embedded, {errs} errors in {round((time.time() - t0) / 60, 1)} min")


if __name__ == "__main__":
    sys.exit(main())
