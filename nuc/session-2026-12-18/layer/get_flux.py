"""12-19 Jason "FLUX.1-dev sure download": bigger plant model for an A/B against XL. Ungated sources only:
city96 GGUF Q6_K transformer (fits 12 GB), text encoders / tokenizers / VAE / scheduler from FLUX.1-dev (12-19: schnell got gated too; Jason accepted the dev licence, token from Pass "Hugging face API " at run time; same T5,
CLIP-L and VAE as dev, Apache-2.0, no sign-in gate), RedAIGC Flux LayerDiffuse (transparency LoRA + TransparentVAE).
FLUX.1-dev weights are under the FLUX.1 [dev] non-commercial licence: check terms before selling anything made with it."""
from huggingface_hub import hf_hub_download, snapshot_download
D = "/models/flux"
print(hf_hub_download("city96/FLUX.1-dev-gguf", "flux1-dev-Q6_K.gguf", local_dir=D), flush=True)
print(snapshot_download("black-forest-labs/FLUX.1-dev", local_dir=D + "/base",
      allow_patterns=["model_index.json", "scheduler/*", "text_encoder/*", "text_encoder_2/*", "tokenizer/*", "tokenizer_2/*", "vae/*"]), flush=True)
for f in ("layerlora.safetensors", "TransparentVAE.pth"): print(hf_hub_download("RedAIGC/Flux-version-LayerDiffuse", f, local_dir=D + "/layerdiffuse"), flush=True)
print("done", flush=True)
