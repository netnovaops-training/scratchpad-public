"""12-18 Jason ("license" is fine for him): Hunyuan3D-2mini (fits 12 GB) weights + code. Tencent Hunyuan Community
License: not for EU/UK/South Korea; >1M monthly users needs Tencent's licence. Re-runnable."""
import os, urllib.request, zipfile, io
from huggingface_hub import snapshot_download
print(snapshot_download("tencent/Hunyuan3D-2mini"), flush=True)
dst = "/models/3d"; os.makedirs(dst, exist_ok=True)
if not os.path.exists(f"{dst}/Hunyuan3D-2"):
    z = urllib.request.urlopen("https://github.com/Tencent-Hunyuan/Hunyuan3D-2/archive/refs/heads/main.zip").read()
    zipfile.ZipFile(io.BytesIO(z)).extractall(dst); os.rename(f"{dst}/Hunyuan3D-2-main", f"{dst}/Hunyuan3D-2")
print("done", os.listdir(dst), flush=True)
