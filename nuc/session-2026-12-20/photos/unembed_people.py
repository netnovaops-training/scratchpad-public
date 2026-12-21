"""unembed_people.py (2026-12-20): take the STAG tags back OUT of people/animal photos that embed_keywords.py v1
tagged (2018/03, 75 photos). Jason: people/animal photos stay untagged until he names them himself.
Removes only the STAG tags (each one listed in the photo's .xmp sidecar); pixels hash-checked; file time kept;
the current file is copied to _originals-holding/embed-backup first. Rows go to embed-state.csv as "unembedded".
Usage: python -I unembed_people.py [--dry-run]
"""
import argparse, csv, datetime, os, shutil, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import embed_keywords as E

ap = argparse.ArgumentParser(); ap.add_argument("--dry-run", action="store_true"); a = ap.parse_args()
with open(E.STATE, encoding="utf-8", newline="") as f:
    rows = list(csv.DictReader(f))
done = {r["rel"] for r in rows if r["status"] == "unembedded"}
todo = sorted({r["rel"] for r in rows if r["status"] == "embedded"} - done)
out = open(E.STATE, "a", encoding="utf-8", newline=""); w = csv.DictWriter(out, E.FIELDS)
os.makedirs(E.TMP, exist_ok=True); counts = {}
for i, rel in enumerate(todo, 1):
    p = os.path.join(E.LIB, rel); tags = [t for t in E.tags_of(p + ".xmp") if t != "st"]
    if not (E.SKIP_TAGS & set(tags)):
        status, note = "kept", "not a people/animal photo"
    elif a.dry_run:
        status, note = "dry-run", ""
    else:
        loc = os.path.join(E.TMP, "un" + os.path.splitext(p)[1].lower()); shutil.copy2(p, loc); before = E.pixels(loc)
        args = os.path.join(E.TMP, "unargs.txt")
        with open(args, "w", encoding="utf-8") as f:
            f.write("-charset\nfilename=utf8\n-codedcharacterset=utf8\n-P\n-overwrite_original\n")
            for t in tags:
                f.write(f"-XMP-dc:Subject-={t}\n-IPTC:Keywords-={t[:64]}\n")
            f.write(loc + "\n")
        r = subprocess.run([E.EXIF, "-@", args], capture_output=True, text=True, encoding="utf-8", timeout=120, stdin=subprocess.DEVNULL)
        left = set(tags) & set(E.current_keywords(loc))
        if r.returncode or E.pixels(loc) != before or left:
            status, note = "error", f"rc {r.returncode}, tags left {len(left)}; NAS file untouched"
        else:
            bk = os.path.join(E.BACKUP, rel)
            if not os.path.exists(bk):
                os.makedirs(os.path.dirname(bk), exist_ok=True); shutil.copy2(p, bk)
            st = os.stat(p); part = p + ".embed-part"; shutil.copyfile(loc, part); os.utime(part, (st.st_atime, st.st_mtime)); os.replace(part, p)
            status, note = ("unembedded", "") if E.pixels(p) == before else ("error", "pixels differ after replace")
    counts[status] = counts.get(status, 0) + 1
    print(f"{i:4d} {status:10s} {rel} {note}", flush=True)
    if not a.dry_run:
        w.writerow(dict(time=datetime.datetime.now().isoformat(timespec="seconds"), rel=rel, status=status, ntags=len(tags), note=note)); out.flush()
print("done", counts)
