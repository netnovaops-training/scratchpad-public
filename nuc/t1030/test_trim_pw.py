#!/usr/bin/env python3
"""test_trim_pw.py - Abyss in-browser TRIMMER in real Chrome (Playwright), 2026-11-24 (T0999). PC against the SANDBOX.

    ssh server@100.64.0.10 bash ~/sandbox/abyss-trim/sb.sh up
    python test_trim_pw.py OUT_DIR          (opens its own ssh tunnel for 18343; needs ffmpeg + ffprobe on the PC)

Admin context = Jason's browser (sends X-Auth-Email; the sandbox Caddy adds the proxy secret). The recipient context
sends nothing. Checks: a 20 s H.264/AAC MP4 (key frame every 2 s) picked on /new gets a Trim button; the dialog shows
its length; the end handle drags; typed times, nudge buttons and the arrow keys move the handles; the length shown is
5.0 s; the loop preview stays inside the selection and wraps; "Save to library" writes Trimmed/YYYY/MM/test20-trim.mp4
on the server, byte for byte the browser's cut; "Use the cut" replaces the file: still MP4, it PLAYS, its duration is
within one key-frame interval (2 s) of 5 s, and its video packets are a run of the original's packets (ffprobe MD5
per packet: no re-encode); sent as a one-time link it opens and plays for the recipient, then the link is spent; a
WAV sound trims too (same container out); a file the browser can't read shows "the original is kept" and stays
untouched; no page errors. Screenshots in OUT_DIR.
"""
import base64
import hashlib
import io
import json
import math
import os
import pathlib
import struct
import subprocess
import sys
import time
import wave

from playwright.sync_api import sync_playwright

NUC = "server@100.64.0.10"
AB = "http://127.0.0.1:18343"
ADMIN = "pw@example.test"
KEY_INTERVAL = 2.0
out = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else "trim-shots")
out.mkdir(parents=True, exist_ok=True)
fails = 0



def open_more(pg):
    """T1030: click '#moreOpts summary' only when the disclosure is closed (a second click would close it again;
    Playwright cannot click a control inside a closed <details>)."""
    if pg.locator("#moreOpts").count() and not pg.evaluate("document.getElementById('moreOpts').open"):
        pg.click("#moreOpts summary")

def check(name, cond, extra=""):
    global fails
    fails += not cond
    print(("PASS " if cond else "FAIL ") + name + (("  [" + str(extra) + "]") if extra else ""), flush=True)


def nuc(cmd):
    return subprocess.run(["ssh", "-o", "BatchMode=yes", NUC, cmd], capture_output=True, text=True, timeout=120).stdout


def packet_md5s(path):
    """MD5 of every video packet (ffprobe -show_data_hash): equal hashes = the very same encoded bytes."""
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_packets", "-show_data_hash", "MD5",
                        "-of", "json", str(path)], capture_output=True, text=True, check=True)
    return [p["data_hash"] for p in json.loads(r.stdout)["packets"]]


# ---- test media (made here, nothing personal)
src = out / "test20.mp4"
subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=size=640x360:rate=25:duration=20",
                "-f", "lavfi", "-i", "sine=frequency=440:duration=20", "-c:v", "libx264", "-pix_fmt", "yuv420p",
                "-g", "50", "-keyint_min", "50", "-sc_threshold", "0", "-c:a", "aac", "-shortest", "-movflags", "+faststart",
                str(src)], check=True)
MP4 = src.read_bytes()
wb = io.BytesIO()
with wave.open(wb, "wb") as w:
    w.setnchannels(1)
    w.setsampwidth(2)
    w.setframerate(16000)
    w.writeframes(b"".join(struct.pack("<h", int(8000 * math.sin(2 * math.pi * 440 * i / 16000))) for i in range(16000 * 6)))
WAV = wb.getvalue()
BAD = b"\x00\x00\x00\x20notavideo" + os.urandom(40000)

tunnel = subprocess.Popen(["ssh", "-N", "-o", "ExitOnForwardFailure=yes", "-L", "18343:127.0.0.1:18343", NUC])
time.sleep(3)
errors = []
try:
    with sync_playwright() as pw:
        b = pw.chromium.launch(channel="chrome", headless=True, args=["--disable-gpu", "--autoplay-policy=no-user-gesture-required"])

        def ctx(admin):
            c = b.new_context(viewport={"width": 1000, "height": 1100}, color_scheme="dark",
                              extra_http_headers={"X-Auth-Email": ADMIN} if admin else {})
            c.on("page", lambda pg: pg.on("pageerror", lambda e: errors.append(str(e))))
            return c

        jc = ctx(True)
        jp = jc.new_page()
        jp.on("pageerror", lambda e: errors.append(str(e)))
        jp.goto(AB + "/new")
        jp.set_input_files("#file", files=[{"name": "test20.mp4", "mimeType": "video/mp4", "buffer": MP4}])
        check("a video picked on /new: Trim button + note", jp.is_visible(".thumb .trimb") and jp.is_visible("#trimNote"))
        jp.click(".thumb .trimb")
        jp.wait_for_selector("dialog.trim[open]")
        jp.wait_for_function("() => document.getElementById('trimLen').textContent.includes('of 0:20')", timeout=20000)
        check("dialog: video preview loaded, whole length shown", "Selection 0:20.0 of 0:20.0" in jp.text_content("#trimLen"),
              jp.text_content("#trimLen"))

        # drag the end handle to the middle of the bar
        tl, he = jp.locator("#trimTl").bounding_box(), jp.locator("#trimHe").bounding_box()
        jp.mouse.move(he["x"] + he["width"] / 2, he["y"] + he["height"] / 2)
        jp.mouse.down()
        jp.mouse.move(tl["x"] + tl["width"] * 0.5, he["y"] + he["height"] / 2, steps=8)
        jp.mouse.up()
        end_dragged = jp.input_value("#trimEnd")
        check("drag: the end handle moves to ~0:10", end_dragged.startswith(("0:09", "0:10")), end_dragged)
        # typed times + nudge buttons + keys
        jp.fill("#trimStart", "0:03")
        jp.press("#trimStart", "Tab")
        jp.fill("#trimEnd", "7.9")
        jp.press("#trimEnd", "Tab")
        jp.click("button[aria-label='End 0.1 s later']")
        jp.focus("#trimHs")
        jp.keyboard.press("ArrowRight")
        jp.keyboard.press("ArrowLeft")
        check("typed 0:03 / 7.9, +0.1 on the end, arrow right+left on the start: 0:03.0 to 0:08.0",
              jp.input_value("#trimStart") == "0:03.0" and jp.input_value("#trimEnd") == "0:08.0",
              (jp.input_value("#trimStart"), jp.input_value("#trimEnd")))
        check("length shown: Selection 0:05.0 of 0:20.0", "Selection 0:05.0 of 0:20.0" in jp.text_content("#trimLen"),
              jp.text_content("#trimLen"))
        check("handles are sliders with values (start 3.0, end 8.0)",
              jp.get_attribute("#trimHs", "aria-valuenow") == "3.0" and jp.get_attribute("#trimHe", "aria-valuenow") == "8.0")

        # loop preview
        jp.click("#trimPlay")
        samples = []
        for _ in range(36):
            time.sleep(0.25)
            samples.append(jp.evaluate("() => document.getElementById('trimVid').currentTime"))
        jp.click("#trimPlay")
        wraps = sum(1 for a, c in zip(samples, samples[1:], strict=False) if c < a - 1)
        check("loop preview: playback stays in 0:03-0:08 and wraps back to the start",
              min(samples) >= 2.9 and max(samples) <= 8.3 and wraps >= 1 and max(samples) > 6,
              "min %.2f max %.2f wraps %d" % (min(samples), max(samples), wraps))
        jp.screenshot(path=str(out / "1-trim-dialog.png"))

        # Save to library
        jp.click("#trimSave")
        jp.wait_for_function("() => /Saved to|Not saved|can't|couldn't|isn't/.test(document.getElementById('trimMsg').textContent)", timeout=60000)
        msg = jp.text_content("#trimMsg")
        ym = time.strftime("%Y/%m")
        check("Save to library: 'Saved to Trimmed/YYYY/MM/test20-trim.mp4'", ("Saved to Trimmed/%s/test20-trim.mp4" % ym) in msg, msg)
        jp.screenshot(path=str(out / "2-saved.png"))

        # Use the cut
        jp.click("#trimUse")
        jp.wait_for_function("() => !document.querySelector('dialog.trim').open", timeout=30000)
        info = jp.evaluate("""async () => {
          const f = files[0].file, head = new Uint8Array(await f.slice(0, 12).arrayBuffer());
          const v = document.createElement('video'); v.muted = true; v.playsInline = true;
          v.src = URL.createObjectURL(f); document.body.append(v);
          await new Promise((ok, no) => { v.onloadedmetadata = ok; v.onerror = () => no(new Error('no play')); });
          let frames = 0; const count = () => { frames++; v.requestVideoFrameCallback(count); }; v.requestVideoFrameCallback(count);
          await v.play(); await new Promise(r => setTimeout(r, 1500));
          const res = {name: f.name, type: f.type, size: f.size, ftyp: String.fromCharCode(...head.slice(4, 8)),
            duration: v.duration, playedTo: v.currentTime, frames, trimmed: files[0].trimmed === true,
            b64: await new Promise(r => { const fr = new FileReader(); fr.onload = () => r(fr.result.split(',')[1]); fr.readAsDataURL(f); })};
          v.pause(); v.remove(); return res; }""")
        cut = base64.b64decode(info.pop("b64"))
        (out / "test20-trim.mp4").write_bytes(cut)
        check("Use the cut: the file is replaced (test20-trim.mp4, video/mp4, an MP4 'ftyp')",
              info["name"] == "test20-trim.mp4" and info["type"] == "video/mp4" and info["ftyp"] == "ftyp" and info["trimmed"], info)
        check("the cut PLAYS in Chrome (time advances, frames drawn)", info["playedTo"] > 0.8 and info["frames"] > 10, info)
        check("duration within one key-frame interval (%.0f s) of 5 s" % KEY_INTERVAL, abs(info["duration"] - 5.0) <= KEY_INTERVAL,
              "%.3f s" % info["duration"])
        check("the thumb says trimmed", "trimmed" in jp.text_content(".thumb"))
        po, pc = packet_md5s(src), packet_md5s(out / "test20-trim.mp4")
        at = next((i for i in range(len(po)) if po[i:i + len(pc)] == pc), -1)
        check("no re-encode: the cut's video packets are a run of the original's (same bytes), starting at a key frame",
              at >= 0 and at % 50 == 0 and len(pc) >= 125, "%d packets at original packet %d" % (len(pc), at))
        srv = nuc("sha256sum ~/sandbox/abyss-trim/run/data/trimmed-out/%s/test20-trim.mp4 2>/dev/null | cut -d' ' -f1; "
                  "stat -c %%a ~/sandbox/abyss-trim/run/data/trimmed-out/%s/test20-trim.mp4 2>/dev/null" % (ym, ym)).split()
        check("the saved library file = the browser's cut, byte for byte (mode 640)",
              srv[:1] == [hashlib.sha256(cut).hexdigest()] and srv[1:2] == ["640"], srv)

        # Send the trimmed clip as a one-time item (hold to play off so it plays by itself)
        jp.fill("#to", "Pat")
        if jp.is_checked("#holdView"):
            open_more(jp); jp.click("label[for=holdView]")
        jp.click("#go")
        jp.wait_for_function("() => document.getElementById('out').value.includes('/v/')", timeout=60000)
        link = jp.input_value("#out")
        rc = ctx(False)
        rp = rc.new_page()
        rp.on("pageerror", lambda e: errors.append(str(e)))
        rp.goto(link.replace("https://abyss.example.test", AB))
        rp.wait_for_selector("#open:not(.hidden)", timeout=20000)
        rp.click("#open")
        ok = True
        try:
            rp.wait_for_function("() => { const v = document.querySelector('#stage video'); return v && v.currentTime > 1; }", timeout=20000)
        except Exception:
            ok = False
        rp.screenshot(path=str(out / "3-recipient.png"))
        dur = rp.evaluate("() => { const v = document.querySelector('#stage video'); return v ? v.duration : null; }")
        check("one-time link of the cut: the recipient opens it and it plays", ok, dur)
        check("the recipient's video is the cut (duration about 5 s, not 20)", dur is not None and abs(dur - 5.0) <= KEY_INTERVAL, dur)
        oid = link.split("/v/")[1].split("#")[0]
        time.sleep(1)
        st = rp.evaluate("async id => (await fetch('/api/items/' + id)).status", oid)
        rp2 = rc.new_page()
        rp2.goto(link.replace("https://abyss.example.test", AB))
        time.sleep(2)
        check("the one-time link is spent after that view", not rp2.is_visible("#open"), st)
        rc.close()

        # A sound: same trimmer, same container out (WAV)
        jp.goto(AB + "/new")
        w = jp.evaluate("""async b64 => {
          const bin = Uint8Array.from(atob(b64), c => c.charCodeAt(0));
          const f = await AbyssTrim.cut(new File([bin], 'tone.wav', {type: 'audio/wav'}), 1, 4);
          const h = new Uint8Array(await f.slice(0, 12).arrayBuffer());
          return {name: f.name, type: f.type, length: f.trimInfo.length, riff: String.fromCharCode(...h.slice(0, 4), ...h.slice(8, 12))}; }""",
                        base64.b64encode(WAV).decode())
        mp3 = out / "tone.mp3"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "sine=frequency=440:duration=8", "-c:a", "libmp3lame",
                        "-b:a", "96k", str(mp3)], check=True)
        m3 = jp.evaluate("""async b64 => {
          const bin = Uint8Array.from(atob(b64), c => c.charCodeAt(0));
          const f = await AbyssTrim.cut(new File([bin], 'tone.mp3', {type: 'audio/mpeg'}), 2, 5);
          return {name: f.name, type: f.type, length: f.trimInfo.length}; }""", base64.b64encode(mp3.read_bytes()).decode())
        check("an MP3 sound trims to 3 s plus at most a few frames of decoder lead-in, still MP3 (tone-trim.mp3)", m3["name"] == "tone-trim.mp3"
              and m3["type"] == "audio/mpeg" and 3.0 <= m3["length"] < 3.35, m3)
        check("a WAV sound trims to 3 s, still WAV (tone-trim.wav)", w["name"] == "tone-trim.wav" and w["riff"] == "RIFFWAVE"
              and abs(w["length"] - 3.0) < 0.05, w)

        # Unsupported: the page says so and keeps the original
        jp.set_input_files("#file", files=[{"name": "bad.mp4", "mimeType": "video/mp4", "buffer": BAD}])
        jp.click(".thumb .trimb")
        jp.wait_for_function("() => document.getElementById('trimMsg').textContent.includes('original is kept')", timeout=20000)
        m = jp.text_content("#trimMsg")
        check("unsupported file: a plain message, 'The original is kept.', Use/Save disabled",
              "original is kept" in m and jp.is_disabled("#trimUse") and jp.is_disabled("#trimSave"), m)
        jp.screenshot(path=str(out / "4-unsupported.png"))
        jp.click("#trimKeep")
        kept = jp.evaluate("() => [files[0].file.name, files[0].file.size, !!files[0].trimmed]")
        check("Keep whole: the original stays as it was", kept == ["bad.mp4", len(BAD), False], kept)
        check("trimmer outputs listed nowhere else: one file in the staging folder",
              nuc("find ~/sandbox/abyss-trim/run/data/trimmed-out -type f | wc -l").strip() == "1")
        check("no page errors", not errors, errors[:3])
        b.close()
finally:
    tunnel.terminate()
print("ALL PASS" if not fails else "%d FAILED" % fails)
sys.exit(1 if fails else 0)
