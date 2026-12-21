"""Pilot: animate one still garden picture with Wan 2.2 TI2V-5B and with LTX-Video, to pick the model for the recipe.
Runs in a one-off container (see run_test.sh); models cached in docker volume ai-stack_animate_models (/models).
Usage: python animate_test.py wan|ltx|ltxloop|vace IN.webp OUT.mp4 "motion prompt"
Camera must stay still (it is a window view); only plants, water and light move. Output plays forward then
backward (ping-pong) so it loops with no jump.
Outcome: 12-17 720p x81 Wan stuck at step 0 (12 GB VRAM full); 832x480x49 Wan = 109 s/step (~70 min). Env W,H,N override size (patch test); S = steps, G = Wan guidance (1 = off, ~2x faster).
"""
import sys, time, os
import numpy as np, torch
from PIL import Image
from diffusers.utils import export_to_video

which, src, out, motion = sys.argv[1:5]
NEG = ("camera movement, zoom, pan, shaky, morphing, warping, flicker, text, watermark, people, "
       "blurry, low quality, distorted")
prompt = f"static locked-off camera, a still photograph coming gently alive: {motion}. realistic, natural, subtle"
img = Image.open(src).convert("RGB")
t = time.time()

if which == "wan":
    from diffusers import WanImageToVideoPipeline, AutoencoderKLWan
    mid = "Wan-AI/Wan2.2-TI2V-5B-Diffusers"
    # Two stages (12-17: one-stage load was OOM-killed silently; Docker/WSL RAM cap is 24 GB and
    # UMT5 text encoder ~11 GB + 5B transformer ~10 GB did not fit): encode the prompt on the CPU,
    # free the text encoder, then load transformer + VAE and pass the embeddings.
    import gc
    from transformers import UMT5EncoderModel, AutoTokenizer
    tok = AutoTokenizer.from_pretrained(mid, subfolder="tokenizer")
    te = UMT5EncoderModel.from_pretrained(mid, subfolder="text_encoder", torch_dtype=torch.bfloat16)  # on CPU: ~11 GB would nearly fill the 12 GB card
    def enc(s):
        t = tok([s], padding="max_length", max_length=512, truncation=True, return_tensors="pt")
        with torch.no_grad():
            e = te(t.input_ids, t.attention_mask).last_hidden_state
        n = int(t.attention_mask.sum())          # zero the padding like the pipeline does
        e[:, n:] = 0
        return e.to("cuda")
    pe, ne = enc(prompt), enc(NEG)
    del te; gc.collect(); torch.cuda.empty_cache()
    vae = AutoencoderKLWan.from_pretrained(mid, subfolder="vae", torch_dtype=torch.float32)
    pipe = WanImageToVideoPipeline.from_pretrained(mid, vae=vae, text_encoder=None, tokenizer=None,
                                                   torch_dtype=torch.bfloat16)
    pipe.enable_model_cpu_offload()
    W, H, N, FPS = 832, 480, 49, 24  # Jason 12-17: 720p x81 filled 12 GB VRAM, stuck at step 0
    W, H, N = int(os.environ.get("W", W)), int(os.environ.get("H", H)), int(os.environ.get("N", N))  # patch crops
    frames = pipe(image=img.resize((W, H)), prompt_embeds=pe, negative_prompt_embeds=ne, height=H, width=W,
                  num_frames=N, guidance_scale=float(os.environ.get("G", 5.0)), num_inference_steps=int(os.environ.get("S", 40)),
                  generator=torch.Generator("cpu").manual_seed(int(os.environ.get("SEED", 7)))).frames[0]
elif which == "vace":
    # 12-17 research pick #1 (Wan 2.1 VACE 1.3B, Apache-2.0): per-pixel mask. Every frame is the still; mask black =
    # keep, white = generate. Frame 0 and the last frame fully black (= the exact still, so it loops); the frames in
    # between white only inside MASK (a PNG, white = may move; default: the crop minus a 48 px frozen border).
    from diffusers import AutoencoderKLWan, WanVACEPipeline
    from diffusers.schedulers.scheduling_unipc_multistep import UniPCMultistepScheduler
    from PIL import ImageFilter
    mid = "Wan-AI/Wan2.1-VACE-1.3B-diffusers"
    vae = AutoencoderKLWan.from_pretrained(mid, subfolder="vae", torch_dtype=torch.float32)
    pipe = WanVACEPipeline.from_pretrained(mid, vae=vae, torch_dtype=torch.bfloat16)
    pipe.scheduler = UniPCMultistepScheduler.from_config(pipe.scheduler.config, flow_shift=3.0)
    pipe.enable_model_cpu_offload()
    W, H, N, FPS = 512, 512, 49, 16
    W, H, N = int(os.environ.get("W", W)), int(os.environ.get("H", H)), int(os.environ.get("N", N))
    still = img.resize((W, H))
    if os.environ.get("MASK"):
        move = Image.open(os.environ["MASK"]).convert("L").resize((W, H)).point(lambda v: 255 if v > 127 else 0)
    else:
        move = Image.new("L", (W, H), 0)
        move.paste(255, (48, 48, W - 48, H - 48))
    black = Image.new("L", (W, H), 0)
    vid, msk = [still] * N, [black] + [move] * (N - 2) + [black]
    if os.environ.get("VKEYS"):
        # 12-17 keyframes (Garden Live moments): VKEYS="0:a.png,24:b.png,48:a.png" pins those frames exactly (mask black)
        # and VACE invents the frames between inside MASK, e.g. plain water -> painted alligator -> plain water.
        for kv in os.environ["VKEYS"].split(","):
            i, p = kv.split(":")
            vid[int(i)] = Image.open(p).convert("RGB").resize((W, H)); msk[int(i)] = black
    frames = pipe(video=vid, mask=msk, prompt=prompt, negative_prompt=NEG,
                  height=H, width=W, num_frames=N, num_inference_steps=int(os.environ.get("S", 30)),
                  guidance_scale=float(os.environ.get("G", 5.0)), output_type="pil",
                  generator=torch.Generator("cpu").manual_seed(int(os.environ.get("SEED", 7)))).frames[0]
elif which == "ltxloop":
    # 12-17 (Jason: stop the drift, fade back into place): LTX 0.9.5 (2B, the smallest with frame conditions; 0.9.7
    # is 13B) with the still pinned as BOTH the first and the last frame, so the camera cannot wander off and the
    # clip ends where it began (a true loop, no ping-pong). Text encoder + tokenizer reused from the cached base repo.
    from diffusers import LTXConditionPipeline
    from diffusers.pipelines.ltx.pipeline_ltx_condition import LTXVideoCondition
    from transformers import T5EncoderModel, T5Tokenizer
    base = "Lightricks/LTX-Video"
    te = T5EncoderModel.from_pretrained(base, subfolder="text_encoder", torch_dtype=torch.bfloat16)
    tk = T5Tokenizer.from_pretrained(base, subfolder="tokenizer")
    pipe = LTXConditionPipeline.from_pretrained("Lightricks/LTX-Video-0.9.5", text_encoder=te, tokenizer=tk,
                                                torch_dtype=torch.bfloat16)
    pipe.enable_model_cpu_offload()
    pipe.vae.enable_tiling()
    W, H, N, FPS = 512, 512, 49, 24
    W, H, N = int(os.environ.get("W", W)), int(os.environ.get("H", H)), int(os.environ.get("N", N))
    still = img.resize((W, H))
    conds = [LTXVideoCondition(image=still, frame_index=0), LTXVideoCondition(image=still, frame_index=N - 1)]
    frames = pipe(conditions=conds, prompt=prompt, negative_prompt=NEG, height=H, width=W, num_frames=N,
                  num_inference_steps=int(os.environ.get("S", 30)), guidance_scale=float(os.environ.get("G", 3.0)),
                  generator=torch.Generator("cpu").manual_seed(int(os.environ.get("SEED", 7)))).frames[0]
else:
    from diffusers import LTXImageToVideoPipeline
    pipe = LTXImageToVideoPipeline.from_pretrained("Lightricks/LTX-Video", torch_dtype=torch.bfloat16)
    pipe.enable_model_cpu_offload()
    pipe.vae.enable_tiling()
    W, H, N, FPS = 832, 480, 49, 24  # Jason 12-17 (49 = 8k+1 for LTX)
    W, H, N = int(os.environ.get("W", W)), int(os.environ.get("H", H)), int(os.environ.get("N", N))
    frames = pipe(image=img.resize((W, H)), prompt=prompt, negative_prompt=NEG, height=H, width=W,
                  num_frames=N, num_inference_steps=int(os.environ.get("S", 40)),
                  generator=torch.Generator("cpu").manual_seed(int(os.environ.get("SEED", 7)))).frames[0]

frames = [np.asarray(f) if not isinstance(f, np.ndarray) else f for f in frames]
loop = frames[:-1] if which in ("ltxloop", "vace") else frames + frames[-2:0:-1]   # ltxloop ends on the still: plain loop
export_to_video([f.astype(np.float32) / 255 if f.dtype == np.uint8 else f for f in loop], out, fps=FPS)
print(f"{which} {len(loop)} frames {time.time() - t:.0f}s peak {torch.cuda.max_memory_allocated() // 2**20} MB -> {out}")
