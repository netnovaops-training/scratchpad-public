"""roomcam: motion-triggered video+audio recorder that emails each event (2026-12-02).

Jason is away from 2026-12-03 and wants to know if anyone enters his room. Runs on the NUC with the eMeet C960
(video + its microphone). Nothing is published to the web. The live view + record button (view.py) is reachable over Tailscale only. Clips are kept on the NUC SSD
and copied to the NAS by the separate roomcam-nas-sync container
(so a NAS that is down can never stop the camera from starting).

How it works
- ONE ffmpeg process reads camera + mic and writes four outputs (see ffmpeg_cmd): 5-second h264/aac segments to /buffer (a rolling
  30-minute buffer on the SSD) and a tiny 160x90 grey picture stream (3 frames/s) on stdout for motion detection.
- Triggers: motion, sound (sound.py, dogs ignored) and the view page's Record button.
- Motion = more than MOTION_FRACTION of the small picture differs from a slowly-updated background, for 2 frames
  in a row. An event lasts until GAP_S seconds pass without motion (capped at MAX_EVENT_S, then a new one starts).
- At EARLY_S seconds into an event an early clip is emailed (the "it's happening now" alert); when the event ends
  the full clip is saved to /events (SSD) and emailed.
- Emails go through an outbox folder on the SSD. If the internet is down they wait there and are sent when it
  returns, after an outage report (start, end, length, motion events during it). A heartbeat file also reveals
  when the NUC itself was off (power cut, unplugged): reported at the next start.
- Daily status email at DAILY_HOUR so silence never hides a dead camera. Camera loss (ffmpeg failing) is emailed.
SMTP settings are read from the auth service's env file (mounted read-only); only SMTP_* and MAIL_FROM are used,
and no value is ever logged.
"""
import datetime as dt
import json
import os
import queue
import shutil
import smtplib
import socket
import subprocess
import threading
import time
from email.message import EmailMessage
from pathlib import Path

import numpy as np

BUF, DATA, EVENTS = Path("/buffer"), Path("/data"), Path("/events")
OUTBOX = DATA / "outbox"
VIDEO_DEV, AUDIO_DEV = "/dev/video0", os.environ.get("AUDIO_DEV", "hw:CARD=C960,DEV=0")
W, H, DET_FPS = 160, 90, 3
MOTION_FRACTION = float(os.environ.get("MOTION_FRACTION", "0.02"))
PIXEL_DELTA = 25
GAP_S, EARLY_S, MAX_EVENT_S, PRE_S, POST_S = 30, 20, 600, 5, 10
BUFFER_KEEP_S, EVENTS_KEEP_DAYS = 1800, 30
EMAIL_MAX = 17 * 1024 * 1024          # Gmail allows 25 MB per message; base64 adds a third
DAILY_HOUR = 9
SEG_FMT = "seg_%Y%m%d_%H%M%S.mkv"


def log(msg):
    """Print one timestamped line to the container log (never secrets)."""
    print(time.strftime("%Y-%m-%d %H:%M:%S"), msg, flush=True)


def fmt(ts):
    """Local time as text for emails, e.g. 'Wed Dec 3, 2:05:09 PM'."""
    return dt.datetime.fromtimestamp(ts).strftime("%a %b %-d, %-I:%M:%S %p")


def dur(seconds):
    """Seconds as '1 h 05 min' / '3 min 20 s'."""
    s = int(seconds)
    h, m, s = s // 3600, s % 3600 // 60, s % 60
    return f"{h} h {m:02d} min" if h else (f"{m} min {s} s" if m else f"{s} s")


# ---------------------------------------------------------------- state (survives restarts)
class State:
    """Small JSON file on the SSD: event history, outage start, last daily email."""

    def __init__(self):
        self.path = DATA / "state.json"
        self.lock = threading.Lock()
        try:
            self.d = json.loads(self.path.read_text())
        except (OSError, ValueError):
            self.d = {"events": [], "outage_start": None, "last_daily": ""}

    def save(self):
        """Write atomically."""
        with self.lock:
            tmp = self.path.with_suffix(".tmp")
            tmp.write_text(json.dumps(self.d, indent=1))
            tmp.replace(self.path)


STATE = State()


# ---------------------------------------------------------------- email outbox
def queue_email(subject, body, attachment=None, urgent=False):
    """Put an email in the SSD outbox; the sender thread delivers it when the internet works."""
    name = f"{'0' if urgent else '1'}-{time.time():.3f}.json"
    (OUTBOX / name).write_text(json.dumps({"subject": subject, "body": body,
                                           "attachment": str(attachment) if attachment else None}))
    log(f"queued email: {subject}")


def smtp_settings():
    """SMTP host/port/user/password/from from the mounted auth env file (values never logged)."""
    env = {}
    for line in Path("/secrets/auth.env").read_text().splitlines():
        k, sep, v = line.partition("=")
        if sep and k.strip() in ("SMTP_HOST", "SMTP_PORT", "SMTP_USER", "SMTP_PASSWORD", "MAIL_FROM"):
            env[k.strip()] = v.strip().strip('"').strip("'")
    return env


def send_one(path):
    """Send one outbox item. Returns True when sent (or unsendable and dropped)."""
    item = json.loads(path.read_text())
    s = smtp_settings()
    msg = EmailMessage()
    msg["Subject"], msg["From"], msg["To"] = item["subject"], s.get("MAIL_FROM", s["SMTP_USER"]), s["SMTP_USER"]
    msg.set_content(item["body"])
    att = item.get("attachment")
    if att and Path(att).exists():
        msg.add_attachment(Path(att).read_bytes(), maintype="video", subtype="mp4", filename=Path(att).name)
    with smtplib.SMTP(s["SMTP_HOST"], int(s["SMTP_PORT"]), timeout=120) as c:
        c.starttls()
        c.login(s["SMTP_USER"], s["SMTP_PASSWORD"])
        c.send_message(msg)
    return True


def sender_loop():
    """Deliver outbox items oldest-first (urgent ones first); on failure wait and retry, never drop."""
    while True:
        items = sorted(OUTBOX.glob("*.json"))
        if not items or not NET.online:
            time.sleep(10)
            continue
        try:
            send_one(items[0])
            items[0].unlink()
            log(f"sent {items[0].name}")
        except (OSError, smtplib.SMTPException) as e:
            log(f"send failed ({type(e).__name__}); retry in 60 s")
            time.sleep(60)


# ---------------------------------------------------------------- internet watch
class Net:
    """Tracks whether the internet is reachable; emails an outage report when it comes back."""

    def __init__(self):
        self.online = STATE.d.get("outage_start") is None   # restarted during an outage: keep its start time

    @staticmethod
    def check():
        """True if two well-known hosts answer on TCP within 5 s."""
        for host, port in (("1.1.1.1", 443), ("8.8.8.8", 53)):
            try:
                socket.create_connection((host, port), 5).close()
                return True
            except OSError:
                continue
        return False

    def loop(self):
        """Check every 20 s; three failures in a row = outage."""
        fails = 0
        while True:
            ok = self.check()
            fails = 0 if ok else fails + 1
            if fails >= 3 and self.online:
                self.online = False
                STATE.d["outage_start"] = time.time() - 40
                STATE.save()
                log("internet DOWN")
            elif ok and not self.online:
                self.online = True
                start, end = STATE.d["outage_start"] or time.time(), time.time()
                STATE.d["outage_start"] = None
                STATE.save()
                report("Internet was down", start, end)
                log("internet back")
            time.sleep(20)


def report(what, start, end):
    """Urgent email: an outage (internet or NUC power) and the motion events that happened during it."""
    during = [e for e in STATE.d["events"] if start <= e["start"] <= end]
    lines = [f"{what} from {fmt(start)} to {fmt(end)} ({dur(end - start)}).", ""]
    if "NUC" in what:
        lines.append("While the NUC was off the camera could not record anything.")
    elif during:
        lines.append(f"{len(during)} motion event(s) during the outage. Their videos follow in separate emails:")
        lines += [f"- {fmt(e['start'])}, {dur(e['end'] - e['start'])}" for e in during]
    else:
        lines.append("No motion in your room during the outage.")
    queue_email(f"Room camera: {what.lower()} {dur(end - start)}"
                + (f", {len(during)} event(s)" if during and 'NUC' not in what else ""), "\n".join(lines), urgent=True)


NET = Net()


# ---------------------------------------------------------------- clips
def segments():
    """Finished buffer segments as (start_ts, path), oldest first; the newest one is still being written."""
    out = []
    for p in BUF.glob("seg_*.mkv"):
        try:
            out.append((time.mktime(time.strptime(p.name, SEG_FMT)), p))
        except ValueError:
            continue
    out.sort()
    return out[:-1]


def build_clip(t_from, t_to, out):
    """Join the segments covering [t_from, t_to] into one mp4 (stream copy, keeps audio). Returns out or None."""
    segs = segments()
    pick = [p for i, (s, p) in enumerate(segs)
            if s < t_to and (segs[i + 1][0] if i + 1 < len(segs) else s + 6) > t_from]
    if not pick:
        return None
    lst = out.with_suffix(".txt")
    lst.write_text("".join(f"file '{p}'\n" for p in pick))
    r = subprocess.run(["ffmpeg", "-nostdin", "-loglevel", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(lst),
                        "-c", "copy", "-movflags", "+faststart", str(out)], capture_output=True, text=True)
    lst.unlink(missing_ok=True)
    if r.returncode != 0:
        log(f"clip failed: {r.stderr[-200:]}")
        return None
    return out


def email_copy(clip):
    """A copy small enough to email: re-encode to 854 px wide; cut at EMAIL_MAX if still too big."""
    if clip.stat().st_size <= EMAIL_MAX:
        return clip
    small = clip.with_name(clip.stem + "-email.mp4")
    subprocess.run(["ffmpeg", "-nostdin", "-loglevel", "error", "-y", "-i", str(clip), "-vf", "scale=854:-2",
                    "-c:v", "libx264", "-preset", "veryfast", "-crf", "30", "-c:a", "aac", "-b:a", "64k",
                    "-fs", str(EMAIL_MAX), "-movflags", "+faststart", str(small)], capture_output=True)
    return small


def wait_for(t):
    """Block until the buffer has finished segments past time t (at most ~20 s)."""
    for _ in range(40):
        segs = segments()
        if segs and segs[-1][0] >= t:
            return
        time.sleep(0.5)


JOBS = queue.Queue()


def clip_worker():
    """Builds and emails clips so motion detection never waits on ffmpeg or the NAS."""
    while True:
        kind, ev = JOBS.get()
        try:
            day = time.strftime("%Y-%m-%d", time.localtime(ev["start"]))
            stamp = time.strftime("%Y-%m-%d_%H%M%S", time.localtime(ev["start"]))
            (EVENTS / day).mkdir(parents=True, exist_ok=True)
            if kind == "early":
                t_to = ev["start"] + EARLY_S
                wait_for(t_to)
                clip = build_clip(ev["start"] - PRE_S, t_to, EVENTS / day / f"{stamp}-first{EARLY_S}s.mp4")
                if clip:
                    queue_email(f"Room camera: {ev['why'][0].upper()} {fmt(ev['start'])}",
                                f"{ev['why'][0].capitalize()} at {fmt(ev['start'])}. This is the first {EARLY_S} "
                                "seconds; the full video follows when it goes quiet.", email_copy(clip), urgent=True)
            else:
                t_to = ev["end"] + POST_S
                wait_for(t_to)
                clip = build_clip(ev["start"] - PRE_S, t_to, EVENTS / day / f"{stamp}.mp4")
                if clip:
                    note = ""
                    em = email_copy(clip)
                    if em != clip:
                        note = " The emailed copy is smaller (and may be cut short); the full video is on the NUC and NAS."
                    queue_email(f"Room camera: event {fmt(ev['start'])} ({dur(ev['end'] - ev['start'])})",
                                f"Event from {fmt(ev['start'])} to {fmt(ev['end'])}. "
                                f"Triggered by: {', '.join(ev['why'])}.{note}\n"
                                f"Saved as {day}/{clip.name} in Downloads/Jason-Only/Cam-Events on the NAS.", em)
        except Exception as e:  # keep the worker alive whatever one clip does; the event stays in state.json
            log(f"clip job error: {type(e).__name__}: {e}")


# ---------------------------------------------------------------- housekeeping
def housekeeping():
    """Heartbeat, buffer/event cleanup, daily status email."""
    while True:
        (DATA / "heartbeat").write_text(str(time.time()))
        now = time.time()
        for s, p in segments():
            if now - s > BUFFER_KEEP_S:
                p.unlink(missing_ok=True)
        for d in EVENTS.glob("*"):
            if d.is_dir() and now - d.stat().st_mtime > EVENTS_KEEP_DAYS * 86400:
                shutil.rmtree(d, ignore_errors=True)
        STATE.d["events"] = [e for e in STATE.d["events"] if now - e["start"] < EVENTS_KEEP_DAYS * 86400]
        today = time.strftime("%Y-%m-%d")
        if time.localtime().tm_hour >= DAILY_HOUR and STATE.d.get("last_daily") != today:
            STATE.d["last_daily"] = today
            day_ev = [e for e in STATE.d["events"] if now - e["start"] < 86400]
            free = shutil.disk_usage(EVENTS).free / 1e9
            queue_email(f"Room camera: daily check, {len(day_ev)} event(s) in 24 h",
                        f"The camera is running. Events in the last 24 hours: {len(day_ev)}.\n"
                        + "".join(f"- {fmt(e['start'])}, {dur(e['end'] - e['start'])}, "
                                  f"{', '.join(e.get('why', ['motion']))}\n" for e in day_ev)
                        + f"NUC SSD free: {free:.0f} GB.")
        STATE.save()
        time.sleep(30)


# ---------------------------------------------------------------- events (motion, sound, manual)
class Events:
    """One open event at a time, fed by the motion loop, the sound listener and the record button."""

    def __init__(self):
        self.lock = threading.Lock()
        self.ev = None

    def touch(self, why):
        """Start or extend the event; why = 'motion', 'sound: Speech', 'manual'..."""
        now = time.time()
        with self.lock:
            if self.ev is None:
                self.ev = {"start": now - 1, "end": now, "early": False, "why": [why]}
                log(f"event start: {why}")
            self.ev["end"] = now
            if why not in self.ev["why"] and len(self.ev["why"]) < 6:
                self.ev["why"].append(why)

    def tick(self, force_close=False):
        """Send the early clip and close the event when quiet for GAP_S (or at MAX_EVENT_S / camera loss)."""
        now = time.time()
        with self.lock:
            ev = self.ev
            if ev is None:
                return
            if not ev["early"] and now - ev["start"] >= EARLY_S:
                ev["early"] = True
                JOBS.put(("early", dict(ev)))
            if force_close or now - ev["end"] > GAP_S or now - ev["start"] > MAX_EVENT_S:
                STATE.d["events"].append({"start": ev["start"], "end": ev["end"], "why": ev["why"]})
                STATE.save()
                JOBS.put(("full", dict(ev)))
                log(f"event end ({dur(ev['end'] - ev['start'])}, {', '.join(ev['why'])})")
                self.ev = None


EV = Events()
REQUEST = DATA / "record-request.json"     # written by the view page's Record button


def manual_until():
    """End time of an on-demand recording asked for on the view page (0 if none)."""
    try:
        return float(json.loads(REQUEST.read_text())["until"])
    except (OSError, ValueError, KeyError):
        return 0.0


# ---------------------------------------------------------------- capture
FIFO = Path("/tmp/mic.fifo")


def ffmpeg_cmd(audio):
    """Camera (+ mic) to 5 s segments with a clock, a grey detection stream on stdout, a live JPEG for the
    view page (/live, tmpfs) and, with audio, the mic as 16 kHz mono PCM into the FIFO for the sound trigger."""
    cmd = ["ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error",
           "-f", "v4l2", "-input_format", "mjpeg", "-video_size", "1280x720", "-framerate", "15",
           "-thread_queue_size", "512", "-i", VIDEO_DEV]
    if audio:
        cmd += ["-f", "alsa", "-thread_queue_size", "2048", "-ac", "2", "-ar", "48000", "-i", AUDIO_DEV]
    clock = ("drawtext=fontfile=/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf:text='%{localtime\\:%Y-%m-%d %X}':"
             "x=10:y=10:fontsize=24:fontcolor=white:box=1:boxcolor=black@0.5")
    cmd += ["-filter_complex", f"[0:v]{clock},split=3[rec][d][lv];[d]fps={DET_FPS},scale={W}:{H},format=gray[det];"
            "[lv]fps=4,scale=854:-2[live]", "-map", "[rec]"]
    if audio:
        cmd += ["-map", "1:a", "-c:a", "aac", "-b:a", "96k"]
    cmd += ["-c:v", "libx264", "-preset", "veryfast", "-crf", "29", "-g", "30", "-pix_fmt", "yuv420p",
            "-f", "segment", "-segment_time", "5", "-reset_timestamps", "1", "-strftime", "1", str(BUF / SEG_FMT),
            "-map", "[det]", "-f", "rawvideo", "pipe:1",
            "-map", "[live]", "-q:v", "6", "-f", "image2", "-update", "1", "-atomic_writing", "1", "/live/live.jpg"]
    if audio:
        cmd += ["-map", "1:a", "-ac", "1", "-ar", "16000", "-f", "s16le", "-y", str(FIFO)]
    return cmd


def sound_thread():
    """Feed the sound listener for as long as ffmpeg writes the FIFO; reopen after each ffmpeg restart."""
    import sound  # local module; imported here so a model problem cannot stop video recording
    while True:
        try:
            sound.listen(FIFO, lambda label, db: EV.touch(f"sound: {label}"), log)
        except Exception as e:  # keep listening after any model/stream error
            log(f"sound listener error: {type(e).__name__}: {e}")
            time.sleep(5)


def capture_loop():
    """Run ffmpeg, detect motion on its small stream, honour the record button. Restarts ffmpeg if it dies."""
    audio, fails, warned = True, 0, False
    if not FIFO.exists():
        os.mkfifo(FIFO)
    threading.Thread(target=sound_thread, daemon=True).start()
    while True:
        p = subprocess.Popen(ffmpeg_cmd(audio), stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        started, bg, hits = time.time(), None, 0
        size = W * H
        while True:
            buf = p.stdout.read(size)
            if len(buf) < size:
                break
            if fails and time.time() - started > 60:
                if warned:
                    queue_email("Room camera: recording again", f"The camera is recording again since {fmt(started)}.",
                                urgent=True)
                fails, warned = 0, False
            f = np.frombuffer(buf, np.uint8).astype(np.float32)
            if bg is None:
                bg = f
                continue
            frac = float((np.abs(f - bg) > PIXEL_DELTA).mean())
            bg = bg * 0.95 + f * 0.05
            hits = hits + 1 if frac > MOTION_FRACTION else 0
            if hits >= 2:
                EV.touch("motion")
            if time.time() < manual_until():
                EV.touch("manual")
            EV.tick()
        p.kill()
        err = p.stderr.read().decode(errors="replace")[-300:]
        EV.tick(force_close=True)   # camera died mid-event: still save what was recorded
        fails += 1
        log(f"ffmpeg stopped (audio={audio}, try {fails}): {err.strip()}")
        if audio and fails >= 3 and time.time() - started < 30:
            audio = False
            log("audio input failing; recording video only")
            queue_email("Room camera: microphone not working",
                        "The camera microphone failed three times; recording continues with video only (no sound "
                        "trigger).", urgent=True)
        if fails >= 3 and not warned:
            warned = True
            queue_email("Room camera: CAMERA NOT RECORDING",
                        f"The camera stopped at {fmt(time.time())} (unplugged or failed). Last error:\n{err}",
                        urgent=True)
        time.sleep(5)


def main():
    """Start-up checks (NUC-off report, armed email), then run all threads."""
    for d in (BUF, DATA, OUTBOX, EVENTS):
        d.mkdir(parents=True, exist_ok=True)
    hb = DATA / "heartbeat"
    if hb.exists():
        last = float(hb.read_text() or 0)
        if time.time() - last > 180:
            report("The NUC (and camera) was off", last, time.time())
    queue_email("Room camera: armed", f"The room camera started at {fmt(time.time())}. You will get an email for "
                "each motion or sound event (dogs ignored), a daily check at 9 AM, and an outage report if the "
                "internet drops.", urgent=True)
    for fn in (sender_loop, NET.loop, clip_worker, housekeeping):
        threading.Thread(target=fn, daemon=True).start()
    capture_loop()


if __name__ == "__main__":
    main()
