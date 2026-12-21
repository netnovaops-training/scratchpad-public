"""Download Civitai LoRAs into /models/loras (12-18). The API key is read from stdin only (never argv/env/URL/log);
sent as an Authorization header. Prints names and sizes only. Usage: <key on stdin> | python civitai_get.py <modelId>..."""
import sys, json, os, urllib.request
key = sys.stdin.readline().strip()
os.makedirs("/models/loras", exist_ok=True)
H = {"User-Agent": "imagine-local/1.0"}
for mid in sys.argv[1:]:
    m = json.load(urllib.request.urlopen(urllib.request.Request(f"https://civitai.com/api/v1/models/{mid}", headers=H), timeout=60))
    v = next((v for v in m["modelVersions"] if "SDXL" in (v.get("baseModel") or "")), m["modelVersions"][0])
    f = next((f for f in v["files"] if f["name"].endswith(".safetensors")), v["files"][0])
    name = f"{mid}-{f['name']}"; dest = f"/models/loras/{name}"
    if os.path.exists(dest): print("have", name); continue
    req = urllib.request.Request(v["downloadUrl"], headers={**H, "Authorization": "Bearer " + key})
    with urllib.request.urlopen(req, timeout=600) as r, open(dest + ".part", "wb") as o:
        while (b := r.read(1 << 20)): o.write(b)
    os.replace(dest + ".part", dest)
    print(f"got {name} ({os.path.getsize(dest) / 1e6:.0f} MB) base={v.get('baseModel')} words={v.get('trainedWords', [])[:3]}")
