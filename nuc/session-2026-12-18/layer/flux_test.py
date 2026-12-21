"""12-19 A/B: FLUX.1-dev (GGUF Q6_K) + RedAIGC Flux LayerDiffuse vs the XL library render, same plant prompt.
Flux reads long prompts (T5, 512 tokens) instead of XL's 77, so the full description goes in.
Run in imagine with the batch paused (gpu_run.sh), PYTHONPATH=/models/pylib-flux:/models/flux/ld (newer diffusers + gguf
only for this job). Output /models/flux/ab-flux-<name>.png + seconds."""
import sys, time, torch, numpy as np
from PIL import Image
from diffusers import FluxPipeline, FluxTransformer2DModel, GGUFQuantizationConfig
from vae import TransparentVAE
D = "/models/flux"
PROMPTS = {
 "onion": "a clump of wild onions, Allium, growing on a lake shore: thin hollow grass-like green leaves and round ball-shaped "
          "pale lilac flower heads on thin upright stalks, the whole clump with its base, seen from the side at eye level, "
          "isolated on a transparent background, photorealistic, natural soft daylight, highly detailed, sharp focus",
 "oak": "a single broad mature English oak tree in summer with a dense rounded dark green crown, standing alone, the entire tree "
        "fully visible from the roots to the very top of the crown, isolated on a transparent background, photorealistic, "
        "soft hazy summer daylight, highly detailed",
}
tr = FluxTransformer2DModel.from_single_file(f"{D}/flux1-dev-Q6_K.gguf", config=f"{D}/base", subfolder="transformer", torch_dtype=torch.bfloat16,
                                             quantization_config=GGUFQuantizationConfig(compute_dtype=torch.bfloat16))
p = FluxPipeline.from_pretrained(f"{D}/base", transformer=tr, torch_dtype=torch.bfloat16)
p.load_lora_weights(f"{D}/layerdiffuse", weight_name="layerlora.safetensors")
p.enable_model_cpu_offload()   # T5 (~9.5 GB bf16) + Q6 transformer (~9.8 GB) do not fit 12 GB together
tv = TransparentVAE(p.vae, p.vae.dtype)
tv.load_state_dict(torch.load(f"{D}/layerdiffuse/TransparentVAE.pth", weights_only=True), strict=False); tv.to("cuda")
for name, pr in PROMPTS.items():
    if len(sys.argv) > 1 and name not in sys.argv[1:]: continue
    t = time.time(); W = H = 1024
    lat = p(prompt=pr, width=W, height=H, num_inference_steps=28, guidance_scale=3.5, output_type="latent",
            generator=torch.Generator("cpu").manual_seed(11)).images
    lat = p._unpack_latents(lat, H, W, p.vae_scale_factor)
    lat = (lat / p.vae.config.scaling_factor) + p.vae.config.shift_factor
    with torch.no_grad(): _, x = tv.decode(lat.to("cuda", p.vae.dtype), aug=False)
    x = x.clamp(0, 1).permute(0, 2, 3, 1)
    Image.fromarray((x * 255).float().cpu().numpy().astype(np.uint8)[0]).save(f"{D}/ab-flux-{name}.png")
    print(name, round(time.time() - t), "s", flush=True)
