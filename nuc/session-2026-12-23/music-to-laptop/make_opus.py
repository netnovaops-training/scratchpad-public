"""Build the laptop's Opus 128k copy of the clean music Library (Jason, 2026-12-23).

Source: NAS Music/Library over SMB (read only, never changed). Output: D:\\music-laptop\\Library,
same folders, every mp3/flac/wav as .opus; jpg/png copied as-is.
Tags: ffmpeg -map_metadata 0 copies every text tag (artist, album, track, MusicBrainz ids,
ReplayGain...). Cover: ffmpeg cannot put a picture stream in Ogg Opus (tested 12-23:
"Unsupported codec id in stream 1"), so the embedded front cover is copied with mutagen as
METADATA_BLOCK_PICTURE, the standard Opus cover field.
A file is written to <name>.part first and renamed only when complete, so the sender
(send_opus.sh) never ships half a file. Re-running skips finished files (resumable).
Usage: python make_opus.py [--jobs 16] [--limit N]
"""
import argparse, base64, io, os, shutil, subprocess, time
from concurrent.futures import ThreadPoolExecutor, as_completed
from mutagen import File as MFile
from mutagen.flac import FLAC, Picture
from mutagen.oggopus import OggOpus
from PIL import Image

SRC = r"\\192.168.1.68\Music\Library"
OUT = r"D:\music-laptop\Library"
HERE = os.path.dirname(os.path.abspath(__file__))
LOG = os.path.join(HERE, "opus.log")
AUDIO = (".mp3", ".flac", ".wav")


RENAME = {}  # rel -> output rel, for songs whose .opus name would collide (filled in main)


def out_name(rel):
    if rel in RENAME:
        return RENAME[rel]
    base, ext = os.path.splitext(rel)
    return base + ".opus" if ext.lower() in AUDIO else rel


def find_collisions(rels):
    """12-23: Singles/Gorillaz/Stylo.flac and Stylo.mp3 (different versions, 262 s vs 233 s)
    both became Stylo.opus; two jobs wrote one .part and the cover step crashed. The first
    (mp3, then flac, then wav: the AUDIO order) keeps the plain name, the others get ' (mp3)' etc."""
    groups = {}
    for r in rels:
        b, e = os.path.splitext(r)
        if e.lower() in AUDIO:
            groups.setdefault(b.lower(), []).append(r)
    for g in groups.values():
        g.sort(key=lambda r: AUDIO.index(os.path.splitext(r)[1].lower()))
        for r in g[1:]:
            b, e = os.path.splitext(r)
            RENAME[r] = f"{b} ({e[1:].lower()}).opus"


def front_cover(src):
    """Return a mutagen Picture for the source's embedded cover, or None."""
    try:
        if src.lower().endswith(".flac"):
            pics = FLAC(src).pictures
            pics = sorted(pics, key=lambda p: p.type != 3)
            return pics[0] if pics else None
        m = MFile(src)
        if m is None or not m.tags:
            return None
        apics = [v for k, v in m.tags.items() if k.startswith("APIC")]
        if not apics:
            return None
        a = sorted(apics, key=lambda x: x.type != 3)[0]
        p = Picture()
        p.type, p.mime, p.desc, p.data = int(a.type), a.mime, a.desc or "", a.data
        return p
    except Exception:
        return None


def shrink(p):
    """Big covers (12-23 test: 2.8 MB per track = ~20 GB over the library) become a
    1000 px JPEG, still sharp on a laptop. Small covers stay byte-identical."""
    if p is None or len(p.data) <= 400_000:
        return p
    try:
        im = Image.open(io.BytesIO(p.data)).convert("RGB")
        im.thumbnail((1000, 1000))
        b = io.BytesIO(); im.save(b, "JPEG", quality=88)
        p.data, p.mime, p.width, p.height, p.depth = b.getvalue(), "image/jpeg", im.width, im.height, 24
    except Exception:
        pass
    return p


def do_one(rel):
    src = os.path.join(SRC, rel.replace("/", "\\"))
    dst = os.path.join(OUT, out_name(rel).replace("/", "\\"))
    if os.path.exists(dst):
        return "skip", rel
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    part = dst + ".part"
    if not rel.lower().endswith(AUDIO):
        shutil.copyfile(src, part)
        os.replace(part, dst)
        return "copy", rel
    cmd = ["ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", "-y", "-i", src,
           "-map", "0:a:0", "-map_metadata", "0", "-c:a", "libopus", "-b:a", "128k",
           "-vbr", "on", "-f", "ogg", part]
    r = subprocess.run(cmd, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=900)
    damaged = r.returncode != 0 and "Decode error rate" in r.stderr
    if damaged:
        # 12-23: Singles/Aria/Dido.mp3 on the NAS is damaged (70% bad frames, only ~198 of
        # 412 s decode). Keep what decodes rather than nothing; logged as DAMAGED.
        r = subprocess.run(cmd[:6] + ["-max_error_rate", "1"] + cmd[6:], stdin=subprocess.DEVNULL,
                           capture_output=True, text=True, timeout=900)
    if r.returncode != 0 or not os.path.exists(part):
        if os.path.exists(part):
            os.remove(part)
        return "FAIL", f"{rel} :: {r.stderr.strip()[-300:]}"
    pic = shrink(front_cover(src))
    if pic is not None:
        o = OggOpus(part)
        o["metadata_block_picture"] = [base64.b64encode(pic.write()).decode("ascii")]
        o.save()
    os.replace(part, dst)
    return ("DAMAGED" if damaged else "enc"), rel


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--jobs", type=int, default=16)
    ap.add_argument("--limit", type=int, default=0)
    a = ap.parse_args()
    rels = [l.split("\t")[0] for l in open(os.path.join(HERE, "src.tsv"), encoding="utf-8") if l.strip()]
    rels = [r for r in rels if not os.path.basename(r).lower() == "desktop.ini"]
    find_collisions(rels)
    if a.limit:
        rels = rels[: a.limit]
    t0, n, fails = time.time(), 0, 0
    with open(LOG, "a", encoding="utf-8") as log, ThreadPoolExecutor(a.jobs) as ex:
        log.write(f"--- start {time.ctime()} files={len(rels)} jobs={a.jobs}\n")
        futs = [ex.submit(do_one, r) for r in rels]
        for f in as_completed(futs):
            try:
                st, msg = f.result()
            except Exception as e:
                st, msg = "FAIL", repr(e)
            n += 1
            if st == "DAMAGED":
                log.write(f"DAMAGED source, partial audio kept: {msg}\n")
            if st == "FAIL":
                fails += 1
                log.write(f"FAIL {msg}\n")
            if n % 200 == 0 or st == "FAIL":
                log.write(f"{n}/{len(rels)} fails={fails} {time.time()-t0:.0f}s\n")
                log.flush()
        log.write(f"--- DONE {n}/{len(rels)} fails={fails} {time.time()-t0:.0f}s\n")
    open(os.path.join(HERE, "opus.done"), "w").write(time.ctime())


if __name__ == "__main__":
    main()
