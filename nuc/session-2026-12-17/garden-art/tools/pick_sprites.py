"""Pick one good cut-out per stitched sprite (Jason 12-17: "some are missing some of the limbs and branches").
Candidates per sprite, best first: white-key cuts (key/, redo-key/, redo2-key/ seeds), then rembg cuts (cut-final/,
redo-cut/). Each is graded by the local gemma4 (tools/grade.py); the first PASS is copied to sprites-picked/.
Run only when no drawing batch is running: gemma4 and RealVisXL share the 12 GB card. Prints one line per sprite."""
import glob, os, pathlib, shutil, subprocess, sys
os.chdir(pathlib.Path(__file__).resolve().parent.parent)
out = pathlib.Path("sprites-picked"); out.mkdir(exist_ok=True)
names = sorted(pathlib.Path(p).stem for p in glob.glob("out/sprite/*.webp"))
for n in names:
    if (out / f"{n}.webp").exists():
        continue
    cands = [f"key/{n}.webp", f"redo-key/{n}.webp", *sorted(glob.glob(f"redo2-key/{n}~*.webp")), f"cut-final/{n}.webp", f"redo-cut/{n}.webp"]
    cands = [c for c in cands if os.path.exists(c)]
    won = None
    for c in cands:
        r = subprocess.run([sys.executable, "tools/grade.py", c], capture_output=True, text=True).stdout
        if r.startswith("PASS"): won = c; break
    if won: shutil.copy2(won, out / f"{n}.webp")
    print(f"{n}: {'picked ' + won if won else 'NONE PASSED (' + str(len(cands)) + ' tried)'}", flush=True)
