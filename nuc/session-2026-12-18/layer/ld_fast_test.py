import sys, time, os, torch
sys.path.insert(0, "/models/layer")
import ld_core
from diffusers import EulerDiscreteScheduler
os.makedirs("/tmp/ldfast", exist_ok=True)
p = ld_core.load()
p.load_lora_weights("ByteDance/SDXL-Lightning", weight_name="sdxl_lightning_8step_lora.safetensors", adapter_name="light")
names = p.get_list_adapters()["unet"]; print("adapters", names, flush=True)
p.set_adapters(names, [1.0] * len(names))
p.scheduler = EulerDiscreteScheduler.from_config(p.scheduler.config, timestep_spacing="trailing")
J = [("oak", "a single mature white oak tree with a broad wide spreading rounded crown and thick short trunk, entire tree fully visible from roots to top, photorealistic, natural daylight, highly detailed bark and leaves"),
     ("willow", "a single weeping willow tree, entire tree fully visible from roots to top, long drooping branches, photorealistic, natural daylight, highly detailed")]
for n, pr in J:
    for s in (11, 23):
        t = time.time(); im = ld_core.draw(p, pr, s, steps=8, cfg=1.0)
        im.save(f"/tmp/ldfast/{n}-s{s}.png"); print(n, s, round(time.time() - t, 1), flush=True)
