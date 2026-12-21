"""LayerDiffuse on RealVisXL v5 (12-18): the model draws the subject AND its own alpha, so no backdrop/keying.
Reusable loader for every library/scene job. Runs inside the PC `imagine` container:
PYTHONPATH=/models/pylib:/models/layerdiffuse:/models/layer python ...
Weights: rootonchair/diffuser_layerdiffuse (transparent attn LoRA, diffusers format),
LayerDiffusion/layerdiffusion-v1 (transparent VAE decoder), madebyollin/sdxl-vae-fp16-fix (base VAE, fp16-safe)."""
import torch
from diffusers import StableDiffusionXLPipeline
from huggingface_hub import hf_hub_download
from safetensors.torch import load_file
from layer_diffuse.models import TransparentVAEDecoder

MODEL = "/models/realvisxl-v5"
NEG = ("cropped, cut off, out of frame, partial, text, watermark, signature, frame, border, ground, grass floor, "
       "shadow on ground, multiple objects, blurry, lowres, cartoon, illustration, painting, deformed, "
       "background scenery, forest background, landscape, horizon, sky, "
       "studio product photo, mirror reflection, reflective table, drop shadow, cast shadow, mulch ring, soil patch, dirt mound")   # 12-18 pilot   # 12-18 A/B: rocks came out as a whole forest scene


DETAIL = 0.7   # 12-18 A/B (oak + rock, seed 23): add-detail-xl 0.5-1.0 sharpens leaves and branch structure, no colour shift


def load(detail=DETAIL):
    vae = TransparentVAEDecoder.from_pretrained("madebyollin/sdxl-vae-fp16-fix", torch_dtype=torch.float16)
    vae.config.force_upcast = False
    vae.set_transparent_decoder(load_file(hf_hub_download("LayerDiffusion/layerdiffusion-v1", "vae_transparent_decoder.safetensors")))
    p = StableDiffusionXLPipeline.from_pretrained(MODEL, vae=vae, torch_dtype=torch.float16, variant="fp16",
                                                  use_safetensors=True, add_watermarker=False).to("cuda")
    p.load_lora_weights("rootonchair/diffuser_layerdiffuse", weight_name="diffuser_layer_xl_transparent_attn.safetensors", adapter_name="transparent")
    if detail:
        p.load_lora_weights("LyliaEngine/add-detail-xl", weight_name="add-detail-xl.safetensors", adapter_name="detail")
        p.set_adapters(["transparent", "detail"], [1.0, detail])
    return p


QUALITY = "photorealistic, highly detailed, sharp focus, natural soft daylight"


def fit(p, prompt, limit=75):
    """12-19: SDXL's CLIP reads 77 tokens; library prompts ran longer, so the trailing "photorealistic, highly detailed,
    sharp focus" was silently cut on every picture (log: "truncated because CLIP can only handle 77 tokens").
    Keep the subject (first chunk), then the quality words, then the other chunks in order while they fit."""
    n = lambda t: len(p.tokenizer(t).input_ids) - 2
    if n(prompt) <= limit: return prompt
    q = set(QUALITY.split(", ")); parts = [c.strip() for c in prompt.split(",") if c.strip() and c.strip() not in q]
    out = parts[0] + ", " + QUALITY
    for c in parts[1:]:
        if n(out + ", " + c) <= limit: out += ", " + c
    return out


def draw(p, prompt, seed, w=896, h=1344, steps=30, cfg=6.0, neg=NEG):
    prompt = fit(p, prompt); g = torch.Generator("cuda").manual_seed(seed)
    out = p(prompt=prompt, negative_prompt=neg, width=w, height=h, num_inference_steps=steps,
            guidance_scale=cfg, generator=g, return_dict=False)[0]
    return out[0]  # PIL RGBA



_plain = {}


def draw_hi(p, prompt, seed, w=896, h=1344, steps=30, cfg=6.0, neg=NEG, scale=1.6, strength=.35, steps2=28):
    """12-18 Jason "it does so much better when the images are much larger": compose at SDXL's native size (bigger
    first passes repeat subjects), enlarge `scale`x, then repaint only the COLOUR at that size (img2img ~.35 keeps the
    shape, adds fine leaf/petal detail) with the plain VAE and the transparency LoRA off; alpha = the enlarged
    LayerDiffuse alpha. (Latent-space hires through the transparent VAE failed twice: config placeholder, fp16/fp32.)"""
    from PIL import Image
    from diffusers import StableDiffusionXLImg2ImgPipeline, AutoencoderKL
    return detail(p, draw(p, prompt, seed, w, h, steps, cfg, neg), prompt, seed, cfg, neg, scale, strength, steps2)


def detail(p, rgba, prompt, seed, cfg=6.0, neg=NEG, scale=1.6, strength=.35, steps2=28):
    """Detail pass alone, so the batch only spends it on pictures that already passed check_sprite (12-18 A/B on a
    lake-shore clump, seed 11: 1152x896 -> 1840x1432, petals and stems visibly crisper, 29 s vs ~15 s)."""
    from PIL import Image
    from diffusers import StableDiffusionXLImg2ImgPipeline, AutoencoderKL
    w, h = rgba.size; prompt = fit(p, prompt)
    W2, H2 = int(w * scale) // 8 * 8, int(h * scale) // 8 * 8
    big = rgba.resize((W2, H2), Image.LANCZOS)
    rgb = Image.alpha_composite(Image.new("RGBA", big.size, (128, 128, 128, 255)), big).convert("RGB")
    if "i2i" not in _plain:
        vae = AutoencoderKL.from_pretrained("madebyollin/sdxl-vae-fp16-fix", torch_dtype=torch.float16).to("cuda")
        vae.enable_tiling(); c = dict(p.components); c["vae"] = vae
        _plain["i2i"] = StableDiffusionXLImg2ImgPipeline(**c)
    names = p.get_active_adapters()
    p.set_adapters(["detail"], [DETAIL]) if "detail" in names else p.disable_lora()
    try:
        out = _plain["i2i"](prompt=prompt, negative_prompt=neg, image=rgb, strength=strength, num_inference_steps=steps2,
                            guidance_scale=cfg, generator=torch.Generator("cuda").manual_seed(seed)).images[0]
    finally:
        p.enable_lora(); p.set_adapters(["transparent", "detail"], [1.0, DETAIL]) if "detail" in names else None
    out = out.convert("RGBA"); out.putalpha(big.getchannel("A")); return out
