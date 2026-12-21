"""h264-convert (2026-12-19, Jason): every hour (or at once when woken), find videos in the Jellyfin General and Private shares whose
video codec is not H.264, re-encode them to H.264 + AAC .mp4 next to the original, check the copy, then move the
original to a hold folder; holds older than HOLD_DAYS are deleted. Only those two folders (Jason 12-19).

Safety: a copy replaces the original only after (1) ffmpeg exit 0, (2) a full decode pass with no errors,
(3) duration within 1 s / 1 %. Files changed in the last SETTLE_S (2 min) are skipped (still copying). A file that fails
3 times is left alone and listed in state.json. Deletes only touch paths inside HOLD (realpath checked).
Logs one JSON line per event to stdout (docker logs h264-convert).
Wake-up: creating /wake/wake starts a pass within 15 s (Novashare does this after filing a video)."""
import json, os, shutil, stat, subprocess, sys, tempfile, time

LIBS = {"general": "/media/general", "private": "/media/private"}
HOLD = "/hold"
STATE = "/hold/state.json"
VIDEO_EXT = {".mp4", ".mkv", ".mov", ".m4v", ".avi", ".webm", ".wmv", ".ts", ".m2ts", ".flv", ".3gp"}
HOLD_DAYS = float(os.environ.get("HOLD_DAYS", "7"))
INTERVAL = int(os.environ.get("INTERVAL_S", "3600"))
SETTLE_S = int(os.environ.get("SETTLE_S", "120"))
MAX_TRIES = 3
THREADS = os.environ.get("FFMPEG_THREADS", "4")
# Security review 12-19: real video containers only (no playlist/concat/image demuxers that can pull in other files)
OK_FORMATS = {"mov", "mp4", "m4a", "3gp", "3g2", "mj2", "matroska", "webm", "avi", "asf", "mpegts", "flv"}
SAFE_IN = ["-protocol_whitelist", "file"]


def log(event, **kw):
    print(json.dumps({"t": time.strftime("%Y-%m-%dT%H:%M:%S"), "event": event, **kw}), flush=True)


def load_state():
    try:
        with open(STATE) as f:
            return json.load(f)
    except (OSError, ValueError):
        return {"failed": {}, "ok": {}}


def save_state(st):
    tmp = STATE + ".tmp"
    with open(tmp, "w") as f:
        json.dump(st, f, indent=1)
    os.replace(tmp, STATE)


def probe(path):
    """(video codec, audio codec or None, duration s) or None if ffprobe cannot read it."""
    r = subprocess.run(["ffprobe", *SAFE_IN, "-v", "error", "-show_entries",
                        "stream=codec_type,codec_name:format=duration,format_name",
                        "-of", "json", path], capture_output=True, text=True, timeout=120)
    if r.returncode:
        return None
    d = json.loads(r.stdout or "{}")
    fmts = [f for f in d.get("format", {}).get("format_name", "").split(",") if f in OK_FORMATS]
    if not fmts:
        return None
    v = next((s["codec_name"] for s in d.get("streams", []) if s.get("codec_type") == "video"
              and s.get("codec_name") not in ("mjpeg", "png")), None)
    a = next((s["codec_name"] for s in d.get("streams", []) if s.get("codec_type") == "audio"), None)
    try:
        dur = float(d.get("format", {}).get("duration") or 0)
    except ValueError:
        dur = 0.0
    return (v, a, dur, fmts[0]) if v else None


def same_file(src, ident):
    """True if src is still the same regular, non-link file (dev, inode) that was checked (review 12-19, TOCTOU)."""
    try:
        st = os.lstat(src)
    except OSError:
        return False
    return stat.S_ISREG(st.st_mode) and (st.st_dev, st.st_ino) == ident


def encode(src, tmp, audio, fmt):
    acodec = ["-c:a", "copy"] if audio in ("aac", "mp3") else ["-c:a", "aac", "-b:a", "192k"]
    cmd = ["nice", "-n", "19", "ffmpeg", "-nostdin", "-v", "error", "-y", *SAFE_IN, "-f", fmt, "-i", src, "-map", "0:v:0", "-map", "0:a?",
           "-c:v", "libx264", "-crf", "20", "-preset", "medium", "-pix_fmt", "yuv420p", "-threads", THREADS,
           *acodec, "-movflags", "+faststart", "-f", "mp4", tmp]
    r = subprocess.run(cmd, capture_output=True, text=True)
    return r.returncode == 0, r.stderr[-300:]


def decodes_clean(path):
    r = subprocess.run(["nice", "-n", "19", "ffmpeg", "-nostdin", "-v", "error", *SAFE_IN, "-i", path, "-f", "null", "-"],
                       capture_output=True, text=True)
    return r.returncode == 0 and not r.stderr.strip(), r.stderr[-300:]


def convert(lib, root, src, st):
    sig = [os.path.getmtime(src), os.path.getsize(src)]
    if st.setdefault("ok", {}).get(src) == sig:
        return
    info = probe(src)
    if info is None:
        return
    if info[0] == "h264":
        st["ok"][src] = sig
        return
    vcodec, audio, dur, fmt = info
    st0 = os.lstat(src)
    ident = (st0.st_dev, st0.st_ino)
    stem, _ = os.path.splitext(src)
    final = stem + ".mp4"
    fd, tmp = tempfile.mkstemp(prefix=".h264-", suffix=".tmp.mp4", dir=os.path.dirname(src))  # random, O_EXCL
    os.close(fd)
    rel = os.path.relpath(src, root)
    if final != src and os.path.lexists(final):
        os.remove(tmp)
        log("skip_name_taken", lib=lib, file=rel)
        return
    log("start", lib=lib, file=rel, codec=vcodec, audio=audio, dur=round(dur, 1))
    t0 = time.time()
    ok, err = encode(src, tmp, audio, fmt) if same_file(src, ident) else (False, "file changed before encode")
    why = None
    if not ok:
        why = "encode: " + err
    else:
        clean, err = decodes_clean(tmp)
        out = probe(tmp)
        if not clean:
            why = "decode check: " + err
        elif not out or out[0] != "h264":
            why = "output not h264"
        elif dur and abs(out[2] - dur) > max(1.0, dur * 0.01):
            why = f"duration {out[2]:.1f} vs {dur:.1f}"
    if why:
        if os.path.exists(tmp):
            os.remove(tmp)
        n = st["failed"].get(src, 0) + 1
        st["failed"][src] = n
        log("failed", lib=lib, file=rel, tries=n, why=why)
        return
    if not same_file(src, ident):
        os.remove(tmp)
        log("failed", lib=lib, file=rel, why="file changed during encode")
        return
    held = os.path.join(HOLD, lib, rel + "." + time.strftime("%Y%m%d-%H%M%S"))
    os.makedirs(os.path.dirname(held), exist_ok=True)
    before = os.path.getsize(src)
    shutil.move(src, held)
    os.utime(held)  # hold clock starts now; move keeps the old date, which made old originals expire at once (12-19)
    os.replace(tmp, final)
    st["failed"].pop(src, None)
    st["ok"][final] = [os.path.getmtime(final), os.path.getsize(final)]
    log("done", lib=lib, file=os.path.relpath(final, root), held=os.path.relpath(held, HOLD),
        mb_before=round(before / 1e6, 1), mb_after=round(os.path.getsize(final) / 1e6, 1), secs=round(time.time() - t0))


def sweep_hold():
    cutoff = time.time() - HOLD_DAYS * 86400
    base = os.path.realpath(HOLD)
    for lib in LIBS:
        top = os.path.join(base, lib)
        for dirpath, _, files in os.walk(top):
            for name in files:
                p = os.path.realpath(os.path.join(dirpath, name))
                if p.startswith(top + os.sep) and os.path.getmtime(p) < cutoff:
                    os.remove(p)
                    log("hold_deleted", file=os.path.relpath(p, base))


def one_pass():
    st = load_state()
    for lib, root in LIBS.items():
        if not os.path.isdir(root):
            log("missing_root", lib=lib)
            continue
        for dirpath, dirs, files in os.walk(root):
            dirs[:] = [d for d in dirs if not d.startswith((".", "#", "@"))]
            for name in sorted(files):
                if name.startswith(".") or name.startswith(".h264-") or os.path.splitext(name)[1].lower() not in VIDEO_EXT:
                    continue
                src = os.path.join(dirpath, name)
                real_root = os.path.realpath(root)
                if os.path.islink(src) or not os.path.realpath(src).startswith(real_root + os.sep):
                    continue  # security review 12-19: never follow a link out of the share
                try:
                    if time.time() - os.path.getmtime(src) < SETTLE_S or st["failed"].get(src, 0) >= MAX_TRIES:
                        continue
                    convert(lib, root, src, st)
                except Exception as e:  # one bad file never stops the pass
                    log("error", lib=lib, file=os.path.relpath(src, root), why=repr(e)[:300])
                save_state(st)
    sweep_hold()
    save_state(st)


WAKE = os.environ.get("WAKE_FILE", "/wake/wake")   # own small folder, shared with intake (not the hold)


def wait_for_wake():
    """Sleep up to INTERVAL; return early when someone (Novashare after filing a video) creates /wake/wake."""
    end = time.time() + INTERVAL
    while time.time() < end:
        if os.path.exists(WAKE):
            os.remove(WAKE)
            log("woken")
            time.sleep(30)  # let the copy that rang finish before the settle check
            return
        time.sleep(15)


if __name__ == "__main__":
    once = "--once" in sys.argv
    while True:
        log("pass_start")
        one_pass()
        with open(os.path.join(HOLD, "heartbeat"), "w") as f:
            f.write(str(int(time.time())))
        log("pass_end")
        if once:
            break
        wait_for_wake()
