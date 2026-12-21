"""mkdemo.py - trim, caption and join the demo clips into one H.264 MP4 (no sound)."""
import json
import pathlib
import subprocess
import sys

D = pathlib.Path(sys.argv[1])
OUTF = sys.argv[2]
clips = json.loads((D / "clips.json").read_text())
FONT = "fontfile='C\\:/Windows/Fonts/segoeuib.ttf'"
parts = []


def run(args):
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error"] + args, check=True)


def card(name, line1, line2, secs=4):
    out = D / name
    vf = (f"drawtext={FONT}:text='{line1}':fontcolor=white:fontsize=30:x=(w-tw)/2:y=h/2-50,"
          f"drawtext={FONT}:text='{line2}':fontcolor=0xb48bff:fontsize=18:x=(w-tw)/2:y=h/2+10,format=yuv420p")
    run(["-f", "lavfi", "-i", f"color=c=0x07060f:s=390x844:d={secs}:r=30", "-vf", vf, "-c:v", "libx264", "-crf", "26",
         str(out)])
    return out


parts.append(card("c0.mp4", "Novashare + Abyss", "1-minute demo, test copy, fake people"))
for i, (path, start, cap) in enumerate(clips):
    out = D / f"c{i + 1}.mp4"
    cap = cap.replace(":", ",")
    vf = (f"tpad=stop_mode=clone:stop_duration=2.5,fps=30,"
          f"drawbox=x=0:y=ih-96:w=iw:h=96:color=0x07060f@0.85:t=fill,"
          f"drawtext={FONT}:text='{i + 1}. {cap}':fontcolor=white:fontsize=24:x=(w-tw)/2:y=h-64,format=yuv420p")
    run(["-ss", f"{start:.2f}", "-i", path, "-vf", vf, "-an", "-c:v", "libx264", "-crf", "26", str(out)])
    parts.append(out)
parts.append(card("c9.mp4", "Only Alex could open it", "and only once", 4))
lst = D / "list.txt"
lst.write_text("".join(f"file '{p.as_posix()}'\n" for p in parts))
run(["-f", "concat", "-safe", "0", "-i", str(lst), "-c:v", "libx264", "-crf", "26", "-pix_fmt", "yuv420p",
     "-movflags", "+faststart", "-an", OUTF])
print("ok")
