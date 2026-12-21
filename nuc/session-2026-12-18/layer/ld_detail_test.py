"""A/B: LayerDiffuse alone vs + Detail Tweaker XL (add-detail-xl) at 0.5 / 1.0, same seed and prompt."""
import sys, os, time
sys.path.insert(0, "/models/layer")
import ld_core
os.makedirs("/tmp/lddetail", exist_ok=True)
p = ld_core.load()
from huggingface_hub import list_repo_files
fs = [f for f in list_repo_files("LyliaEngine/add-detail-xl") if f.endswith(".safetensors")]; print("files", fs, flush=True)
p.load_lora_weights("LyliaEngine/add-detail-xl", weight_name=fs[0], adapter_name="detail")
names = p.get_list_adapters()["unet"]; base = [n for n in names if n != "detail"]
J = [("oak", "a single mature white oak tree with a broad wide spreading rounded crown and thick short trunk, the entire tree fully visible from the roots to the very top of the crown, photorealistic, natural soft daylight, highly detailed, sharp focus"),
     ("rock", "a large mossy boulder with lichen resting on the ground, seen from the side at eye level from a few metres away, low angle view across the ground, not from above, photorealistic, natural soft daylight, highly detailed, sharp focus")]
for n, pr in J:
    for wgt in (0.0, 0.5, 1.0):
        p.set_adapters(base + ["detail"], [1.0] * len(base) + [wgt])
        t = time.time(); im = ld_core.draw(p, pr, 23, w=896 if n == "oak" else 1152, h=1344 if n == "oak" else 896)
        im.save(f"/tmp/lddetail/{n}-d{wgt}.png"); print(n, wgt, round(time.time() - t, 1), flush=True)
