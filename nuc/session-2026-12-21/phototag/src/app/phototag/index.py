"""index.py: the GPU indexer. Finds faces (InsightFace buffalo_l) and pets (YOLO11 + DINOv2-small) in the photos STAG
held back for Jason (people/animal tags), saves a small crop and an embedding per detection, reads any names already
in the file (rebuild), then clusters the unnamed detections.

Safe to re-run: a file whose size and mtime did not change is skipped. Two runs at once are refused (lock file).
The NAS is mounted READ-ONLY here; this program never changes a photo.
Usage: python index.py [--limit N] [--folder Library/2025] [--videos] [--cluster-only]
"""
import argparse
import fcntl
import os
import time

import numpy as np
from PIL import Image, ImageOps

import cluster
import meta
from common import (CROPS, DATA, IMAGE_EXT, PHOTOS, SKIP_DIRS, SKIP_TAGS, VIDEO_EXT, connect, log, new_id,
                    abs_of, rel_of, tx)

MAX_SIDE = 2048
FACE_MIN_PX, FACE_MIN_SCORE = 36, 0.60
PET_CLASSES = {14: "bird", 15: "cat", 16: "dog", 17: "horse", 18: "sheep", 19: "cow", 20: "elephant", 21: "bear",
               22: "zebra", 23: "giraffe"}
PET_MIN_SCORE = 0.40
NSFW_CLASSES = {"MALE_BREAST_EXPOSED", "FEMALE_BREAST_EXPOSED", "BUTTOCKS_EXPOSED", "MALE_GENITALIA_EXPOSED",
                "FEMALE_GENITALIA_EXPOSED", "ANUS_EXPOSED"}
NSFW_MIN_SCORE = 0.45
VIDEO_STEP_S, VIDEO_MAX_FRAMES = 2.0, 120
MODELS = os.environ.get("PHOTOTAG_MODELS", "/models")   # baked into the image at build time; nothing downloads later


def sidecar_tags(p):
    x = p + ".xmp"
    if not os.path.exists(x):
        return None
    import re
    t = open(x, encoding="utf-8", errors="ignore").read()
    m = re.search(r"<dc:subject>(.*?)</dc:subject>", t, re.S)
    return re.findall(r"<rdf:li>(.*?)</rdf:li>", m.group(1)) if m else []


def candidates(folder, want_videos):
    """Photos with a people/animal STAG tag (sidecar), and (with --videos) every video."""
    root = os.path.join(PHOTOS, folder) if folder else PHOTOS
    for cur, dirs, files in os.walk(root):
        dirs[:] = sorted(d for d in dirs if not d.startswith(SKIP_DIRS))
        for f in sorted(files):
            p = os.path.join(cur, f)
            low = f.lower()
            if low.endswith(IMAGE_EXT):
                tags = sidecar_tags(p)
                if tags and SKIP_TAGS & set(tags):
                    yield p, "photo"
            elif want_videos and low.endswith(VIDEO_EXT):
                yield p, "video"


class Models:
    def __init__(self):
        import torch  # noqa: F401  (loads CUDA/cuDNN libraries that onnxruntime-gpu reuses)
        from insightface.app import FaceAnalysis
        from transformers import AutoImageProcessor, AutoModel
        from ultralytics import YOLO
        self.face = FaceAnalysis(name="buffalo_l", root=MODELS + "/insightface",
                                 providers=["CUDAExecutionProvider", "CPUExecutionProvider"],
                                 allowed_modules=["detection", "recognition", "genderage"])
        self.face.prepare(ctx_id=0, det_size=(640, 640))
        self.yolo = YOLO(MODELS + "/yolo11m.pt")
        self.dproc = AutoImageProcessor.from_pretrained("facebook/dinov2-small")
        self.dino = AutoModel.from_pretrained("facebook/dinov2-small").to("cuda").eval()
        from nudenet import NudeDetector
        self.nude = NudeDetector()
        import torch as t
        self.torch = t
        self.min_age = []

    def nsfw(self, rgb):
        """(flag, labels) from NudeNet on the whole picture. Exposed chests count (Jason: incl. bare men's chests)."""
        import tempfile
        with tempfile.NamedTemporaryFile(suffix=".jpg") as f:
            rgb.save(f.name, "JPEG", quality=90)
            hits = self.nude.detect(f.name)
        found = sorted({(h["class"], round(float(h["score"]), 2)) for h in hits
                        if h["class"] in NSFW_CLASSES and float(h["score"]) >= NSFW_MIN_SCORE}, key=lambda x: -x[1])
        # safety gate (2026-12-21) uses the highest score of any NSFW class, at any score, against a stricter cut
        top = max((float(h["score"]) for h in hits if h["class"] in NSFW_CLASSES), default=0.0)
        return (1 if found else 0), "; ".join(f"{c} {s}" for c, s in found)[:300], round(top, 3)

    def faces(self, rgb):
        bgr = np.ascontiguousarray(np.asarray(rgb)[:, :, ::-1])
        out = []
        for f in self.face.get(bgr):
            if getattr(f, "age", None) is not None and f.det_score >= FACE_MIN_SCORE:
                self.min_age.append(int(f.age))
            x1, y1, x2, y2 = [float(v) for v in f.bbox]
            if f.det_score < FACE_MIN_SCORE or min(x2 - x1, y2 - y1) < FACE_MIN_PX:
                continue
            out.append(((x1, y1, x2, y2), float(f.det_score), f.normed_embedding.astype(np.float32), None))
        return out

    def pets(self, rgb):
        res = self.yolo.predict(rgb, verbose=False, conf=PET_MIN_SCORE, classes=list(PET_CLASSES))[0]
        boxes = []
        for b in res.boxes:
            x1, y1, x2, y2 = [float(v) for v in b.xyxy[0].tolist()]
            if min(x2 - x1, y2 - y1) < 48:
                continue
            boxes.append(((x1, y1, x2, y2), float(b.conf[0]), PET_CLASSES[int(b.cls[0])]))
        if not boxes:
            return []
        crops = [rgb.crop(tuple(int(v) for v in bx)) for bx, _, _ in boxes]
        with self.torch.no_grad():
            inp = self.dproc(images=crops, return_tensors="pt").to("cuda")
            emb = self.dino(**inp).last_hidden_state[:, 0].float().cpu().numpy()
        emb /= np.linalg.norm(emb, axis=1, keepdims=True) + 1e-9
        return [(bx, sc, e.astype(np.float32), sp) for (bx, sc, sp), e in zip(boxes, emb)]


def load_rgb(path):
    with Image.open(path) as im:
        im = ImageOps.exif_transpose(im).convert("RGB")
    w, h = im.size
    s = min(1.0, MAX_SIDE / max(w, h))
    small = im.resize((max(1, int(w * s)), max(1, int(h * s)))) if s < 1 else im
    return small, (w, h)


def video_frames(path):
    import subprocess
    import tempfile
    d = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path],
                       capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=60).stdout.strip()
    dur = float(d or 0)
    step = max(VIDEO_STEP_S, dur / VIDEO_MAX_FRAMES) if dur else VIDEO_STEP_S
    with tempfile.TemporaryDirectory() as td:
        subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-vf", f"fps=1/{step},scale='min(1280,iw)':-2",
                        "-frames:v", str(VIDEO_MAX_FRAMES), os.path.join(td, "f%04d.jpg")],
                       stdin=subprocess.DEVNULL, timeout=900, check=True)
        for i, f in enumerate(sorted(os.listdir(td))):
            with Image.open(os.path.join(td, f)) as im:
                yield i * step, im.convert("RGB")


def dedupe_video(dets, sim=0.70):
    """Keep the best-scoring detection per look-alike group inside one video."""
    keep = []
    for d in sorted(dets, key=lambda d: -d[3]):
        if all(k[1] != d[1] or float(np.dot(k[4], d[4])) < sim for k in keep):
            keep.append(d)
    return keep


def save_crop(img, box, did):
    x1, y1, x2, y2 = box
    cw, ch = x2 - x1, y2 - y1
    m = 0.25
    c = img.crop((max(0, x1 - m * cw), max(0, y1 - m * ch), min(img.width, x2 + m * cw), min(img.height, y2 + m * ch)))
    c.thumbnail((192, 192))
    sub = os.path.join(CROPS, f"{did // 1000:05d}")
    os.makedirs(sub, exist_ok=True)
    c.save(os.path.join(sub, f"{did}.webp"), "WEBP", quality=80)


def iou(a, b):
    ax2, ay2, bx2, by2 = a["x"] + a["w"], a["y"] + a["h"], b["x"] + b["w"], b["y"] + b["h"]
    iw = max(0.0, min(ax2, bx2) - max(a["x"], b["x"]))
    ih = max(0.0, min(ay2, by2) - max(a["y"], b["y"]))
    inter = iw * ih
    u = a["w"] * a["h"] + b["w"] * b["h"] - inter
    return inter / u if u > 0 else 0.0


def reconcile(con, photo_id, file_meta):
    """Store the file's regions; Phototag-owned ones re-create identities/assignments (rebuild from files)."""
    con.execute("DELETE FROM file_regions WHERE photo_id=?", (photo_id,))
    dets = [dict(r) for r in con.execute("SELECT id, kind, x, y, w, h FROM detections WHERE photo_id=?", (photo_id,))]
    for r in file_meta.get("regions", []):
        con.execute("INSERT INTO file_regions(photo_id,name,type,description,x,y,w,h) VALUES (?,?,?,?,?,?,?,?)",
                    (photo_id, r["name"], r["type"], r["description"], r["x"], r["y"], r["w"], r["h"]))
        if not meta.owned(r) or not r["name"]:
            continue
        kind = "pet" if r["type"] == "Pet" else "face"
        best = max((d for d in dets if d["kind"] == kind), key=lambda d: iou(d, r), default=None)
        if not best or iou(best, r) < 0.5:
            continue
        con.execute("INSERT OR IGNORE INTO identities(name, kind) VALUES (?,?)", (r["name"], kind))
        iid = con.execute("SELECT id FROM identities WHERE name=? AND kind=?", (r["name"], kind)).fetchone()[0]
        auto = r["description"].startswith("auto ")
        score = float(r["description"].split()[1]) if auto and len(r["description"].split()) > 1 else None
        con.execute("INSERT OR IGNORE INTO assignments(detection_id, identity_id, source, score, updated_at) "
                    "VALUES (?,?,?,?,?)", (best["id"], iid, "auto" if auto else "accepted", score, time.time()))


def index_one(con, models, path, kind):
    st = os.stat(path)
    rel = rel_of(path)
    row = con.execute("SELECT id, size, mtime, status FROM photos WHERE path=?", (rel,)).fetchone()
    if row and row["size"] == st.st_size and abs(row["mtime"] - st.st_mtime) < 1 and row["status"] == "ok":
        return "skip"
    dets = []
    models.min_age = []
    nsfw, labels, top = 0, "", 0.0
    if kind == "photo":
        img, size = load_rgb(path)
        for fn, k in ((models.faces, "face"), (models.pets, "pet")):
            for box, sc, emb, sp in fn(img):
                dets.append((None, k, sp, sc, emb, box, img))
        nsfw, labels, top = models.nsfw(img)
        norm = (img.width, img.height)
    else:
        size, norm, raw = None, None, []
        for ts, fr in video_frames(path):
            norm = (fr.width, fr.height)
            for fn, k in ((models.faces, "face"), (models.pets, "pet")):
                for box, sc, emb, sp in fn(fr):
                    raw.append((ts, k, sp, sc, emb, box, fr))
            f_flag, f_labels, f_top = models.nsfw(fr)
            top = max(top, f_top)
            if f_flag and not nsfw:
                nsfw, labels = 1, f"{ts:.0f}s: {f_labels}"
        if norm is None:
            raise RuntimeError("no frames could be read from the video")
        dets = dedupe_video(raw)
        size = norm
    minor = 1 if any(a < 18 for a in models.min_age) else 0
    with tx(con):
        if row:
            con.execute("DELETE FROM detections WHERE photo_id=?", (row["id"],))
            con.execute("UPDATE photos SET size=?, mtime=?, width=?, height=?, indexed_at=?, status='ok', error=NULL, "
                        "nsfw=?, nsfw_labels=?, minor_seen=?, nsfw_max=? WHERE id=?",
                        (st.st_size, st.st_mtime, *(size or (None, None)), time.time(), nsfw, labels, minor, top,
                         row["id"]))
            pid = row["id"]
        else:
            pid = con.execute("INSERT INTO photos(path, kind, size, mtime, width, height, indexed_at, nsfw, "
                              "nsfw_labels, minor_seen, nsfw_max) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                              (rel, kind, st.st_size, st.st_mtime, *(size or (None, None)), time.time(), nsfw,
                               labels, minor, top)).lastrowid
        for ts, k, sp, sc, emb, (x1, y1, x2, y2), img in dets:
            W, H = norm if kind == "video" else (img.width, img.height)
            did = con.execute("INSERT INTO detections(photo_id, frame_ts, kind, species, x, y, w, h, det_score, emb) "
                              "VALUES (?,?,?,?,?,?,?,?,?,?)",
                              (pid, ts, k, sp, x1 / W, y1 / H, (x2 - x1) / W, (y2 - y1) / H, sc,
                               emb.tobytes())).lastrowid
            save_crop(img, (x1, y1, x2, y2), did)
    return pid, len(dets)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--folder", default="")
    ap.add_argument("--videos", action="store_true")
    ap.add_argument("--cluster-only", action="store_true")
    ap.add_argument("--rescreen", action="store_true", help="NSFW-screen photos with no nsfw_max yet (keeps faces)")
    a = ap.parse_args()
    os.makedirs(DATA, exist_ok=True)
    lock = open(os.path.join(DATA, "index.lock"), "w")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        log("warn", "index.locked", msg="another indexer is running")
        return
    con = connect()
    batch = new_id()
    t0 = time.time()
    n = {"seen": 0, "indexed": 0, "skipped": 0, "errors": 0, "detections": 0}
    if a.rescreen:
        rescreen(con, batch, a.limit)
        return
    if not a.cluster_only:
        log("info", "index.start", batch_id=batch, folder=a.folder or "/", videos=a.videos, limit=a.limit)
        models = Models()
        pending_meta = []
        for path, kind in candidates(a.folder, a.videos):
            n["seen"] += 1
            try:
                r = index_one(con, models, path, kind)
                if r == "skip":
                    n["skipped"] += 1
                    continue
                n["indexed"] += 1
                n["detections"] += r[1]
                pending_meta.append((r[0], path))
            except Exception as e:  # one bad file must not stop the run; it is recorded and retried next run
                n["errors"] += 1
                rel = rel_of(path)
                log("error", "index.file", batch_id=batch, path=rel, error=f"{type(e).__name__}: {e}"[:300])
                with tx(con):
                    con.execute("INSERT INTO photos(path, kind, size, mtime, status, error, error_count) "
                                "VALUES (?,?,0,0,'error',?,1) ON CONFLICT(path) DO UPDATE SET status='error', "
                                "error=excluded.error, error_count=error_count+1", (rel, kind, str(e)[:300]))
            if len(pending_meta) >= 50:
                flush_meta(con, pending_meta)
            if n["indexed"] and n["indexed"] % 100 == 0:
                log("info", "index.progress", batch_id=batch, **n, rate=round(n["indexed"] / (time.time() - t0), 2))
            if a.limit and n["indexed"] >= a.limit:
                break
        flush_meta(con, pending_meta)
    groups = cluster.recluster(con)
    for kind in ("face", "pet"):
        cluster.auto_assign(con, kind=kind)   # 12-22: was queue=False per name, so automatic names never reached files
    log("info", "index.done", batch_id=batch, **n, clusters=groups, minutes=round((time.time() - t0) / 60, 1))


def rescreen(con, batch, limit):
    """Backfill the safety gate: NudeNet only, for ok photos screened before nsfw_max existed. A file that changed
    since indexing is left alone (the normal index run re-indexes it); a failure leaves it unscreened (= blocked)."""
    models = Models()
    rows = con.execute("SELECT id, path, kind, size, mtime FROM photos WHERE status='ok' AND nsfw_max IS NULL "
                       "ORDER BY id").fetchall()
    n = {"seen": 0, "screened": 0, "changed": 0, "errors": 0}
    for r in rows[:limit or None]:
        n["seen"] += 1
        path = abs_of(r["path"])
        try:
            st = os.stat(path)
            if st.st_size != r["size"] or abs(st.st_mtime - r["mtime"]) >= 1:
                n["changed"] += 1
                continue
            if r["kind"] == "photo":
                flag, labels, top = models.nsfw(load_rgb(path)[0])
            else:
                flag, labels, top = 0, "", 0.0
                for ts, fr in video_frames(path):
                    f_flag, f_labels, f_top = models.nsfw(fr)
                    top = max(top, f_top)
                    if f_flag and not flag:
                        flag, labels = 1, f"{ts:.0f}s: {f_labels}"
            with tx(con):
                con.execute("UPDATE photos SET nsfw=?, nsfw_labels=?, nsfw_max=? WHERE id=? AND size=? AND mtime=?",
                            (flag, labels, top, r["id"], r["size"], r["mtime"]))
            n["screened"] += 1
        except Exception as e:
            n["errors"] += 1
            log("error", "rescreen.file", batch_id=batch, path=r["path"], error=f"{type(e).__name__}: {e}"[:300])
    log("info", "rescreen.done", batch_id=batch, **n)


def flush_meta(con, pending):
    if not pending:
        return
    got = meta.read_many([p for _, p in pending])
    with tx(con):
        for pid, p in pending:
            reconcile(con, pid, got.get(p, {"regions": []}))
    pending.clear()


if __name__ == "__main__":
    main()
