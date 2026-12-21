"""12-18 Jason: fetch image-to-3D models now so sprite -> 3D is ready later. MIT licensed only (sellable output).
Weights into HF cache (/models/hf); TripoSR code (GitHub zip) into /models/3d/TripoSR. Re-runnable: skips what is there."""
import os, urllib.request, zipfile, io
from huggingface_hub import snapshot_download
for repo in ("stabilityai/TripoSR", "microsoft/TRELLIS-image-large"):
    p = snapshot_download(repo); print(repo, "->", p, flush=True)
dst = "/models/3d"; os.makedirs(dst, exist_ok=True)
if not os.path.exists(f"{dst}/TripoSR"):
    z = urllib.request.urlopen("https://github.com/VAST-AI-Research/TripoSR/archive/refs/heads/main.zip").read()
    zipfile.ZipFile(io.BytesIO(z)).extractall(dst); os.rename(f"{dst}/TripoSR-main", f"{dst}/TripoSR")
if not os.path.exists(f"{dst}/TRELLIS"):
    z = urllib.request.urlopen("https://github.com/microsoft/TRELLIS/archive/refs/heads/main.zip").read()
    zipfile.ZipFile(io.BytesIO(z)).extractall(dst); os.rename(f"{dst}/TRELLIS-main", f"{dst}/TRELLIS")
print("done", os.listdir(dst), flush=True)
