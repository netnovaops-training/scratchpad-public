"""Draws a picture, when and only when the graphics card has nothing better to do.

WHY THIS IS A SEPARATE SERVICE
------------------------------
Ollama owns the GPU for everything that answers a person in real time -- the
phone line, /mama, reading a recipe someone just pasted. Image generation is
the opposite kind of work: nobody is waiting for it, it takes seconds not
milliseconds, and the model is large enough that having it resident would evict
a language model that IS being waited on.

So it lives in its own container with its own lifecycle, and the only rule it
has to obey is: never take memory that something interactive might want.

HOW "DOWNTIME" IS ACTUALLY DECIDED
----------------------------------
Not by a clock, and not by asking Ollama whether it is busy -- both are guesses
that go stale between the check and the work.

It is decided by the card itself. Before loading, this asks CUDA how much
memory is free RIGHT NOW; if there is not comfortably more than the model
needs, it answers "busy" and the caller tries again later. Ollama's keep-alive
means an idle model unloads on its own after half an hour, so free memory IS
the signal that nothing interactive is running.

The model is also dropped after a stretch of no requests, so a burst of
drawing at 3am does not leave 7GB occupied at breakfast when someone rings.

WHAT IT WILL NOT DO
-------------------
It will not pretend. Everything this produces is an illustration, and the
pages that show one say so. It is not for generating photographs of food that
somebody then believes is a photograph of their food.
"""
import asyncio
import io
import os
import time

from fastapi import FastAPI
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel

# RealVisXL V5 from 2026-12-16 (Jason: use the model that draws the ticket
# pictures). A local folder on the imagine_models volume, read offline -- see
# README.md for how it got there. Settings are the ones the ticket art uses
# (D:\scratchpad\nuc\session-2026-12-07\art\gen_art.py): 30 steps, guidance 5.
MODEL = os.getenv("IMAGINE_MODEL", "/models/realvisxl-v5")
WIDTH = int(os.getenv("IMAGINE_WIDTH", "1152"))
HEIGHT = int(os.getenv("IMAGINE_HEIGHT", "896"))
STEPS = int(os.getenv("IMAGINE_STEPS", "30"))
GUIDANCE = float(os.getenv("IMAGINE_GUIDANCE", "5.0"))
# How much room the card must have spare BEFORE we load. Deliberately more than
# the model needs: loading into the last free megabyte is how you make the
# thing somebody is waiting on fail with an out-of-memory error.
NEED_MB = int(os.getenv("IMAGINE_NEED_MB", "8200"))
IDLE_UNLOAD = int(os.getenv("IMAGINE_IDLE_MINUTES", "4")) * 60

app = FastAPI(title="imagine", docs_url=None, redoc_url=None)

_pipe = None
_last_used = 0.0
_lock = asyncio.Lock()          # one drawing at a time; the card is one card


def _free_mb() -> int:
    """Free VRAM on the card, in MB. 0 if we cannot tell."""
    try:
        import torch
        if not torch.cuda.is_available():
            return 0
        free, _total = torch.cuda.mem_get_info()
        return free // (1024 * 1024)
    except Exception:
        return 0


def _load():
    """Bring the model in. Called with the lock held."""
    global _pipe
    if _pipe is not None:
        return _pipe
    import torch
    from diffusers import StableDiffusionXLPipeline
    pipe = StableDiffusionXLPipeline.from_pretrained(
        MODEL, torch_dtype=torch.float16, variant="fp16",
        use_safetensors=True)
    pipe = pipe.to("cuda")
    # Decoding a 1152x896 picture in one go is the one moment that spikes
    # past the steady ~7GB; slicing keeps it inside the room /health promised.
    pipe.vae.enable_slicing()
    pipe.set_progress_bar_config(disable=True)
    # The safety checker is a second model on the card for a use that never
    # sends it anything but cooking steps. The prompts are built in code from
    # recipe text -- there is no free-text path from a browser to here.
    if hasattr(pipe, "safety_checker"):
        pipe.safety_checker = None
    _pipe = pipe
    return _pipe


def _unload():
    global _pipe
    if _pipe is None:
        return
    _pipe = None
    try:
        import gc
        import torch
        gc.collect()
        torch.cuda.empty_cache()
    except Exception:
        pass


async def _reaper():
    """Drop the model after a quiet spell, so idle costs no memory."""
    while True:
        await asyncio.sleep(60)
        if _pipe is not None and _last_used and time.time() - _last_used > IDLE_UNLOAD:
            async with _lock:
                if _pipe is not None and time.time() - _last_used > IDLE_UNLOAD:
                    _unload()


@app.on_event("startup")
async def _start():
    asyncio.create_task(_reaper())


@app.get("/health")
def health():
    return {
        "model": MODEL,
        "loaded": _pipe is not None,
        "free_mb": _free_mb(),
        "need_mb": NEED_MB,
        # The one question a caller actually has. Answered here rather than by
        # making every caller reimplement the same arithmetic against free_mb.
        "room": _pipe is not None or _free_mb() >= NEED_MB,
    }


@app.post("/release")
async def release():
    """Give the card back now, without waiting for the idle timer.

    THE IDLE TIMER IS NOT ENOUGH ON ITS OWN. Once loaded, this holds about 7GB
    and draws one picture in about ten seconds -- so a caller working through a recipe finishes
    in seconds and then, without this, the memory stays taken for another
    twelve minutes for nothing. On a single-GPU box that is twelve minutes in
    which Ollama cannot load a model, which means twelve minutes in which the
    phone line fails.

    So the rule is: whoever asks for a run of drawings says when they are done.
    The timer stays as the backstop for a caller that crashes halfway.
    """
    async with _lock:
        _unload()
    return {"released": True, "free_mb": _free_mb()}


class Ask(BaseModel):
    prompt: str
    negative: str = ""
    seed: int = 0
    # Optional, 2026-12-16 (Jason: "start with a larger picture and then scale
    # it down to fit and save size"). Draw at width x height (SDXL's own sizes
    # look best), then shrink so the longer side is at most out_max, and save
    # as `fmt` ("png" or "webp"). Defaults keep the old behaviour exactly.
    width: int = 0
    height: int = 0
    out_max: int = 0
    fmt: str = "png"


@app.post("/draw")
async def draw(ask: Ask):
    prompt = (ask.prompt or "").strip()[:500]
    if not prompt:
        return JSONResponse({"error": "nothing to draw"}, status_code=400)

    # Checked BEFORE taking the lock so a caller that is told "busy" is not
    # queued behind a drawing it is about to be told it cannot have.
    if _pipe is None and _free_mb() < NEED_MB:
        return JSONResponse(
            {"error": "busy", "free_mb": _free_mb(), "need_mb": NEED_MB},
            status_code=503)

    global _last_used
    async with _lock:
        try:
            pipe = await asyncio.to_thread(_load)
        except Exception as exc:                      # pragma: no cover
            return JSONResponse({"error": f"could not load the model: {exc}"},
                                status_code=503)

        def _run():
            import torch
            gen = None
            if ask.seed:
                gen = torch.Generator("cuda").manual_seed(ask.seed)
            w = min(max(ask.width or WIDTH, 512), 1536) // 64 * 64
            h = min(max(ask.height or HEIGHT, 512), 1536) // 64 * 64
            out = pipe(prompt=prompt, negative_prompt=ask.negative or None,
                       num_inference_steps=STEPS, guidance_scale=GUIDANCE,
                       height=h, width=w, generator=gen)
            img = out.images[0]
            if ask.out_max and max(img.size) > ask.out_max:
                from PIL import Image
                img.thumbnail((ask.out_max, ask.out_max), Image.LANCZOS)
            buf = io.BytesIO()
            if (ask.fmt or "").lower() == "webp":
                img.save(buf, format="WEBP", quality=85, method=6)
            else:
                img.save(buf, format="PNG", optimize=True)
            return buf.getvalue()

        try:
            png = await asyncio.to_thread(_run)
        except Exception as exc:
            # Out of memory here means something interactive grabbed the card
            # between the check and the run. Drop what we hold and say busy --
            # the caller will come back, and the phone line matters more.
            _unload()
            return JSONResponse({"error": f"busy: {exc}"[:200]}, status_code=503)

        _last_used = time.time()

    kind = "image/webp" if (ask.fmt or "").lower() == "webp" else "image/png"
    return Response(content=png, media_type=kind)
