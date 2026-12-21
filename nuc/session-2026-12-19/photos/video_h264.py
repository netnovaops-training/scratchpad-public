"""video_h264.py (2026-12-20): convert Synology Photos videos to H.264 MP4 in verified batches.

Ticket P2-OPS-photos-convert-nas-photos-webp-videos. Jason 12-19: "Everything to H.264" (knowing HEVC sources grow).
Runs on the PC (RTX 4070, h264_nvenc). Library = \\\\192.168.1.68\\home\\Photos.

Per video:
  - skipped: Live Photo halves (.mov next to a same-name .jpg/.heic: Synology pairs them by name), HDR (PQ/HLG:
    8-bit H.264 would wash it out), already H.264 and the re-encode is not smaller;
  - encode locally to M:\\photo-convert\\tmp (NVENC p7, CQ 23, AQ), audio copied if AAC else AAC 160k, metadata
    (creation time, GPS/location atoms) copied, rotation baked in, faststart;
  - verify: full GPU decode with no errors, duration within 1 s, one video stream;
  - original moved to \\\\192.168.1.68\\home\\_originals-holding\\Photos\\<same path> (holding_purge.py deletes it
    7 days later), the MP4 copied into its place with the original's modified time;
  - one row per video in M:\\photo-convert\\video-manifest.csv.
Usage: python video_h264.py --limit 20 [--folder 2018] [--dry-run]
"""
import argparse, csv, datetime, json, os, shutil, subprocess, time

LIB = r"\\192.168.1.68\home\Photos"
HOLD = r"\\192.168.1.68\home\_originals-holding\Photos"
WORK = r"M:\photo-convert"
TMP = os.path.join(WORK, "tmp")
MANIFEST = os.path.join(WORK, "video-manifest.csv")
FIELDS = ["time", "rel", "status", "codec", "orig_bytes", "new_bytes", "seconds", "note"]
EXTS = (".mp4", ".mov", ".m4v", ".3gp", ".avi", ".mkv", ".mts", ".webm")


def probe(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-print_format", "json", "-show_streams", "-show_format", path],
                         capture_output=True, text=True, timeout=120)
    return json.loads(out.stdout or "{}")


def candidates(folder, done):
    root = os.path.join(LIB, folder) if folder else LIB
    for cur, dirs, files in os.walk(root):
        dirs[:] = sorted(d for d in dirs if not d.startswith(("@", "#", ".")))
        names = {f.lower() for f in files}
        for f in sorted(files):
            if not f.lower().endswith(EXTS):
                continue
            rel = os.path.relpath(os.path.join(cur, f), LIB)
            if rel in done:
                continue
            stem = os.path.splitext(f)[0].lower()
            live = any(stem + e in names for e in (".jpg", ".jpeg", ".heic"))
            yield os.path.join(cur, f), rel, live


def convert_one(src, rel, dry):
    info = probe(src)
    v = [s for s in info.get("streams", []) if s.get("codec_type") == "video"]
    a = [s for s in info.get("streams", []) if s.get("codec_type") == "audio"]
    if not v:
        return dict(status="skip", note="no video stream")
    codec = v[0].get("codec_name", "")
    dur = float(info.get("format", {}).get("duration") or 0)
    row = dict(codec=codec, orig_bytes=os.path.getsize(src), seconds=round(dur, 1))
    if v[0].get("color_transfer") in ("smpte2084", "arib-std-b67"):
        return dict(row, status="kept", note="HDR")
    if dry:
        return dict(row, status="dry-run")
    os.makedirs(TMP, exist_ok=True)
    out = os.path.join(TMP, "current.mp4")
    acodec = ["-c:a", "copy"] if a and a[0].get("codec_name") == "aac" else ["-c:a", "aac", "-b:a", "160k"]
    cmd = ["ffmpeg", "-v", "error", "-y", "-i", src, "-map", "0:v:0", "-map", "0:a:0?", "-map_metadata", "0",
           "-c:v", "h264_nvenc", "-preset", "p7", "-tune", "hq", "-rc", "vbr", "-cq", "23", "-b:v", "0",
           "-spatial-aq", "1", "-temporal-aq", "1", "-pix_fmt", "yuv420p", "-profile:v", "high", *acodec,
           "-movflags", "+faststart+use_metadata_tags", out]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=7200)
    if r.returncode != 0:   # 12-20 pilot: a 176x144 MPEG-4 phone clip failed on NVENC; the CPU encoder takes it
        i = cmd.index("h264_nvenc")
        cmd = cmd[:i] + ["libx264", "-preset", "slow", "-crf", "23"] + cmd[cmd.index("-pix_fmt"):]
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=7200)
    if r.returncode != 0:
        return dict(row, status="error", note="encode failed")
    new = os.path.getsize(out)
    row["new_bytes"] = new
    if codec == "h264" and new >= row["orig_bytes"]:
        return dict(row, status="kept", note="already H.264, re-encode not smaller")
    chk = probe(out)
    nd = float(chk.get("format", {}).get("duration") or 0)
    nv = [s for s in chk.get("streams", []) if s.get("codec_type") == "video"]
    dec = subprocess.run(["ffmpeg", "-v", "error", "-hwaccel", "cuda", "-i", out, "-f", "null", "-"],
                         capture_output=True, text=True, timeout=7200)
    problems = []
    if len(nv) != 1 or nv[0].get("codec_name") != "h264": problems.append("not one h264 stream")
    if abs(nd - dur) > 1.0: problems.append(f"duration {dur:.1f}->{nd:.1f}")
    if dec.returncode != 0 or dec.stderr.strip(): problems.append("decode errors")
    if problems:
        return dict(row, status="kept", note="; ".join(problems))
    dest_new = os.path.splitext(src)[0] + ".mp4"
    if dest_new.lower() != src.lower() and os.path.exists(dest_new):
        return dict(row, status="kept", note="an .mp4 with that name already exists")
    hold = os.path.join(HOLD, rel)
    os.makedirs(os.path.dirname(hold), exist_ok=True)
    st = os.stat(src)
    shutil.move(src, hold)                      # original out of the collection first (same volume: a rename)
    part = dest_new + ".part"
    shutil.copyfile(out, part)
    if os.path.getsize(part) != new:            # copy failed: put the original back, nothing lost
        os.remove(part)
        shutil.move(hold, src)
        return dict(row, status="kept", note="copy to NAS failed, original restored")
    os.utime(part, (st.st_atime, st.st_mtime))
    os.replace(part, dest_new)
    os.remove(out)
    return dict(row, status="converted", note="" if dest_new.lower() == src.lower() else "renamed .mp4")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=20)
    ap.add_argument("--folder", default="")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    os.makedirs(WORK, exist_ok=True)
    done = set()
    if os.path.exists(MANIFEST):
        done = {r["rel"] for r in csv.DictReader(open(MANIFEST, encoding="utf-8"))}
    new = not os.path.exists(MANIFEST)
    mf = open(MANIFEST, "a", newline="", encoding="utf-8")
    w = csv.DictWriter(mf, FIELDS)
    if new:
        w.writeheader()
    n = conv = 0
    delta = 0
    t0 = time.time()
    for src, rel, live in candidates(a.folder, done):
        if n >= a.limit:
            break
        n += 1
        if live:
            r = dict(status="kept", note="Live Photo half")
        else:
            try:
                r = convert_one(src, rel, a.dry_run)
            except Exception as e:  # one bad file never stops the batch
                r = dict(status="error", note=type(e).__name__)
        r.update(time=datetime.datetime.now().isoformat(timespec="seconds"), rel=rel)
        if not a.dry_run:
            w.writerow({k: r.get(k, "") for k in FIELDS}); mf.flush()
        if r["status"] == "converted":
            conv += 1; delta += int(r["orig_bytes"]) - int(r["new_bytes"])
        print(f"{n:4} {r['status']:9} {r.get('codec',''):5} {int(r.get('orig_bytes') or 0)/1e6:8.1f}->"
              f"{int(r.get('new_bytes') or 0)/1e6:8.1f} MB {r.get('note','')} {rel}", flush=True)
    print(json.dumps(dict(looked_at=n, converted=conv, saved_gb=round(delta / 1e9, 3),
                          minutes=round((time.time() - t0) / 60, 1), dry_run=a.dry_run)))


if __name__ == "__main__":
    main()
