"""nsfw_move.py (2026-12-21): move the photos/videos Jason ticked on the NSFW review page to the NAS private share.

Ticket P2-API-jellyfin-music-photos-libraries-free-local part 2. Jason 12-21: "Tag and move", destination
private/Photos/<year>/, GPS kept inside every file. Reads M:\\photo-convert\\nsfw-review.csv (last choice per file).
Per ticked file:
  year = EXIF/QuickTime DateTimeOriginal/CreateDate (exiftool), else the file's modified time;
  copy to \\\\NAS\\private\\Photos\\<year>\\<name> (name taken -> "<stem> (2)<ext>"), modified time kept;
  SHA-256 of the copy must equal the source: the file is byte-identical, so GPS and all metadata survive;
  then the source (and its .xmp sidecar) is moved, not deleted, to \\\\NAS\\home\\_originals-holding\\nsfw-moved\\<rel>
  (same share: a rename).
12-21 Jason: "Move them to Private too": the pre-conversion original in _originals-holding\\Photos (same path, any
extension) and an embed-backup copy, if any, are copied to private\\Photos\\<year>\\originals\\, SHA-256 checked, and
only then removed from the home share, so no NSFW copy stays there. Nothing else is deleted.
Rows to M:\\photo-convert\\nsfw-moved.csv; re-runs skip files already moved.
Usage: python -I nsfw_move.py [--do] [--limit N]     (default = dry run: prints the plan, touches nothing)
       python -I nsfw_move.py --back SHAFILE --do       (12-21 "Private -> Library" tab: each sha256 listed in
       SHAFILE that is in Private goes back to its old library folder, SHA-256 checked; held originals stay in
       private/Photos/<year>/originals; its review choice is set to "no" so it is not moved again)
"""
import argparse, csv, datetime, hashlib, json, os, shutil, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

LIB = r"\\192.168.1.68\home\Photos"
DEST = r"\\192.168.1.68\private\Photos"
HOLD = r"\\192.168.1.68\home\_originals-holding\nsfw-moved"
HELD = [r"\\192.168.1.68\home\_originals-holding\Photos", r"\\192.168.1.68\home\_originals-holding\embed-backup"]
WORK = r"M:\photo-convert"
CHOICES = os.path.join(WORK, "nsfw-review.csv")
OUT = os.path.join(WORK, "nsfw-moved.csv")
EXIF = r"M:\tools\exiftool\exiftool.exe"
FIELDS = ["time", "sha256", "src", "dest", "status", "note"]


def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def year(path):
    r = subprocess.run([EXIF, "-charset", "filename=utf8", "-j", "-d", "%Y", "-api", "LargeFileSupport=1",
                        "-DateTimeOriginal", "-CreateDate", path],
                       capture_output=True, text=True, encoding="utf-8", timeout=120, stdin=subprocess.DEVNULL)
    try:
        d = json.loads(r.stdout)[0]
    except (ValueError, IndexError):
        d = {}
    for k in ("DateTimeOriginal", "CreateDate"):
        y = str(d.get(k, ""))
        if y.isdigit() and 1990 <= int(y) <= datetime.date.today().year:
            return y
    return str(datetime.date.fromtimestamp(os.path.getmtime(path)).year)


def free_name(folder, name):
    stem, ext = os.path.splitext(name)
    p, n = os.path.join(folder, name), 2
    while os.path.exists(p):
        p = os.path.join(folder, f"{stem} ({n}){ext}"); n += 1
    return p


def held_copies(src):
    """Pre-conversion original / embed backup of this library file: same relative path, any extension."""
    rel_stem = os.path.splitext(os.path.relpath(src, LIB))[0]
    out = []
    for base in HELD:
        folder = os.path.dirname(os.path.join(base, rel_stem))
        stem = os.path.basename(rel_stem).lower()
        if os.path.isdir(folder):
            out += [os.path.join(folder, f) for f in os.listdir(folder)
                    if os.path.splitext(f)[0].lower() == stem and not f.lower().endswith(".xmp")]
    return out


def move_verified(src, folder):
    """Copy src into folder (free name), SHA-256 equal, then remove src. Returns the new path."""
    os.makedirs(folder, exist_ok=True)
    dest = free_name(folder, os.path.basename(src))
    want, part = sha(src), dest + ".part"
    shutil.copyfile(src, part)
    st = os.stat(src)
    os.utime(part, (st.st_atime, st.st_mtime))
    if sha(part) != want:
        os.remove(part)
        raise IOError("copy differs, held original kept")
    os.replace(part, dest)
    os.remove(src)
    if os.path.exists(src + ".xmp"):
        os.remove(src + ".xmp")
    return dest


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--do", action="store_true")
    ap.add_argument("--limit", type=int, default=100000)
    ap.add_argument("--only", help="file with one sha256 per line: move only these (12-21 per-page Move button)")
    ap.add_argument("--back", help="file with one sha256 per line: move these from Private back to the library")
    a = ap.parse_args()
    if a.back:
        return back(a)
    last = {}
    with open(CHOICES, encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            last[r["sha256"]] = r
    moved = set()
    if os.path.exists(OUT):
        with open(OUT, encoding="utf-8", newline="") as f:
            state = {}
            for r in csv.DictReader(f):   # last status wins: moved, then moved-back = in the library again
                if r["status"] in ("moved", "moved-back"):
                    state[r["sha256"]] = r
            moved = {k for k, r in state.items() if r["status"] == "moved"}
    import kids_remove   # 12-21: kids bath/potty photos are wiped, never moved to Private
    kids = {k["sha256"] for k in kids_remove.candidates()}
    last = {k: r for k, r in last.items() if k not in kids}
    only = {l.strip() for l in open(a.only, encoding="utf-8") if l.strip()} if a.only else None
    todo = [r for r in last.values() if r["nsfw"] == "yes" and r["sha256"] not in moved
            and (only is None or r["sha256"] in only)][:a.limit]
    print(f"ticked {sum(r['nsfw'] == 'yes' for r in last.values())}, already moved {len(moved)}, this run {len(todo)}"
          f"{'' if a.do else ' (dry run)'}", flush=True)
    new = not os.path.exists(OUT)
    out = open(OUT, "a", encoding="utf-8", newline="") if a.do else None
    w = csv.DictWriter(out, FIELDS) if out else None
    if w and new:
        w.writeheader()
    counts = {}
    for r in todo:
        src = r["path"]
        if not os.path.exists(src):
            status, dest, note = "missing", "", "source not found"
        else:
            dest = free_name(os.path.join(DEST, year(src)), os.path.basename(src))
            held = held_copies(src)
            status, note = ("planned", f"{len(held)} held original(s) too") if not a.do else ("", "")
            if a.do:
                try:
                    os.makedirs(os.path.dirname(dest), exist_ok=True)
                    want = sha(src)
                    part = dest + ".part"
                    shutil.copyfile(src, part)
                    st = os.stat(src)
                    os.utime(part, (st.st_atime, st.st_mtime))
                    if sha(part) != want:
                        os.remove(part); status, note = "error", "copy differs, source untouched"
                    else:
                        os.replace(part, dest)
                        rel = os.path.relpath(src, LIB)
                        hold = os.path.join(HOLD, rel)
                        os.makedirs(os.path.dirname(hold), exist_ok=True)
                        shutil.move(src, hold)
                        if os.path.exists(src + ".xmp"):
                            shutil.move(src + ".xmp", hold + ".xmp")
                        for h in held:   # 12-21: originals follow to private\Photos\<year>\originals
                            move_verified(h, os.path.join(os.path.dirname(dest), "originals"))
                        status, note = "moved", f"{len(held)} held original(s) moved"
                except Exception as e:   # one bad file never stops the run
                    status, note = "error", f"{type(e).__name__}: {e}"[:200]
        counts[status] = counts.get(status, 0) + 1
        if w:
            w.writerow(dict(time=datetime.datetime.now().isoformat(timespec="seconds"), sha256=r["sha256"], src=src,
                            dest=dest, status=status, note=note)); out.flush()
    print("done", counts, flush=True)


def in_private():
    """sha256 -> last 'moved' row, for files that are in Private now (12-21 Private -> Library tab)."""
    state = {}
    if os.path.exists(OUT):
        with open(OUT, encoding="utf-8", newline="") as f:
            for r in csv.DictReader(f):
                if r["status"] in ("moved", "moved-back"):
                    state[r["sha256"]] = r
    return {k: r for k, r in state.items() if r["status"] == "moved"}


def back(a):
    want = {l.strip() for l in open(a.back, encoding="utf-8") if l.strip()}
    rows = [r for k, r in in_private().items() if k in want]
    print(f"move back {len(rows)}{'' if a.do else ' (dry run)'}", flush=True)
    if not a.do:
        return
    new = not os.path.exists(OUT)
    with open(OUT, "a", encoding="utf-8", newline="") as out, open(CHOICES, "a", encoding="utf-8", newline="") as ch:
        w = csv.DictWriter(out, FIELDS)
        if new:
            w.writeheader()
        cw = csv.DictWriter(ch, ["time", "sha256", "path", "score", "kind", "nsfw"])
        counts = {}
        for r in rows:
            now = datetime.datetime.now().isoformat(timespec="seconds")
            try:
                dest = move_verified(r["dest"], os.path.dirname(r["src"]))
                hold = os.path.join(HOLD, os.path.relpath(r["src"], LIB))
                if os.path.exists(hold):   # the parked library copy is the same file: drop it, keep one
                    os.remove(hold)
                    if os.path.exists(hold + ".xmp"):
                        shutil.move(hold + ".xmp", dest + ".xmp")
                status, note = "moved-back", ""
                cw.writerow(dict(time=now, sha256=r["sha256"], path=dest, score="", kind="", nsfw="no"))
            except Exception as e:
                dest, status, note = "", "error", f"back: {type(e).__name__}: {e}"[:200]
            counts[status] = counts.get(status, 0) + 1
            w.writerow(dict(time=now, sha256=r["sha256"], src=r["dest"], dest=dest, status=status, note=note))
            out.flush(); ch.flush()
        print("done", counts, flush=True)


if __name__ == "__main__":
    main()
