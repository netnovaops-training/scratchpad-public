"""cut_vloops.py - turn each 15-min 360p download into ONE small loop clip (Jason 12-17: "Many are just 8 min loops",
"Maybe 360 p"). Frames at 2 fps, 32x18 grey; a 20 s stretch from minute 1 is matched against everything after
1.5 min later; a match >= 0.97 means the video repeats, so one cycle is kept (seamless). No match: keep 8 min and the
page cross-fades at the seam. Encode: 640x360 H.264 CRF 30, no sound, faststart (~15-25 MB).
Still-picture videos (almost no frame-to-frame change) and broken downloads are skipped and listed.
Usage: cut_vloops.py RAW_DIR OUT_DIR. Prints name, loop seconds (or 'none'), output MB. Skips finished outputs."""
import subprocess, sys, pathlib, numpy as np
raw, out = map(pathlib.Path, sys.argv[1:3]); out.mkdir(exist_ok=True)
FPS, W, H = 2, 32, 18
for f in sorted(raw.glob("*.mp4")):
    dst = out / f.name
    if dst.exists(): continue
    b = subprocess.run(["ffmpeg", "-v", "error", "-i", str(f), "-vf", f"fps={FPS},scale={W}:{H},format=gray", "-f", "rawvideo", "-"], capture_output=True).stdout
    fr = np.frombuffer(b, np.uint8).reshape(-1, W * H).astype(np.float32)
    if len(fr) < 400:
        print(f"{f.stem:34} SKIP broken or too short ({len(fr)} frames)", flush=True); continue
    motion = float(np.abs(np.diff(fr[::FPS], axis=0)).mean())
    if motion < 0.4:
        print(f"{f.stem:34} SKIP still picture (motion {motion:.2f})", flush=True); continue
    s0, L = 60 * FPS, 20 * FPS
    ref = fr[s0:s0 + L].ravel(); ref = (ref - ref.mean()) / (ref.std() + 1e-6)
    best, at = -1.0, 0
    for i in range(s0 + 90 * FPS, len(fr) - L):
        seg = fr[i:i + L].ravel(); seg = (seg - seg.mean()) / (seg.std() + 1e-6)
        c = float((ref * seg).mean())
        if c > best: best, at = c, i
    loop = (at - s0) / FPS if best >= 0.97 else None
    start, dur = 60, (loop if loop and loop <= 720 else 480)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", str(start), "-t", f"{dur:.2f}", "-i", str(f), "-an",
                    "-vf", "scale=640:360:force_original_aspect_ratio=increase,crop=640:360", "-c:v", "libx264",
                    "-preset", "slow", "-crf", "30", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(dst)], check=True)
    print(f"{f.stem:34} loop {loop if loop else 'none':>7} match {best:.3f} motion {motion:.1f}  {dst.stat().st_size / 1e6:.1f} MB", flush=True)
