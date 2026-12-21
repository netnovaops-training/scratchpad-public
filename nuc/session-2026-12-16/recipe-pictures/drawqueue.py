"""Step pictures drawn automatically after a recipe is kept, nobody asked.

Jason, 2026-12-16: "have the images generate automatically after the recipe
has been done without prompting anybody ... the next step after the offload
of the recipe after a 10 minute cooldown". So Keep only puts the recipe on
this list with a due time; main.py's _draw_queue_worker draws it once:

  1. the 10 minutes are up (KITCHEN_DRAW_COOLDOWN_MINUTES), and
  2. Ollama is quiet -- nothing of Kitchen's own holds the parse lock, and no
     loaded model was used in the last QUIET_SECONDS, on two checks in a row
     (Jason: if Ollama is answering someone, wait until it is free).

Then the worker unloads Ollama, draws on imagine (RealVisXL), pushes each
picture to Tandoor and tells Jason. The list is a JSON file in the data
folder, so a restart or a deploy inside the 10 minutes loses nothing.
"""
import datetime as _dt
import json
import os
import time

import httpx

from . import core, vram

QUEUE = core.DATA_DIR / "draw_queue.json"
COOLDOWN = int(core.os.getenv("KITCHEN_DRAW_COOLDOWN_MINUTES", "10")) * 60
QUIET_SECONDS = int(core.os.getenv("KITCHEN_OLLAMA_QUIET_SECONDS", "90"))
# Ollama's own OLLAMA_KEEP_ALIVE (10m on this stack). A model's expires_at is
# last-use + this, so how much of it is left says how long ago it was used.
KEEP_ALIVE = int(core.os.getenv("KITCHEN_OLLAMA_KEEP_ALIVE_SECONDS", "600"))


def _load() -> dict:
    try:
        return json.loads(QUEUE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _save(q: dict) -> None:
    tmp = QUEUE.with_suffix(".tmp")
    tmp.write_text(json.dumps(q, indent=1), encoding="utf-8")
    os.replace(tmp, QUEUE)


def add(draft_id: str, due: float | None = None) -> None:
    """Queue a recipe. An entry already waiting keeps its earlier time."""
    q = _load()
    when = due if due is not None else time.time() + COOLDOWN
    q[draft_id] = min(q.get(draft_id, when), when)
    _save(q)


def due() -> list:
    """Draft ids whose time has come, oldest first."""
    now = time.time()
    return [d for d, t in sorted(_load().items(), key=lambda kv: kv[1]) if t <= now]


def done(draft_id: str) -> None:
    q = _load()
    if q.pop(draft_id, None) is not None:
        _save(q)


def waiting() -> int:
    return len(_load())


async def ollama_quiet() -> bool:
    """True when nobody is being answered by Ollama right now."""
    if vram.busy():
        return False
    try:
        async with httpx.AsyncClient(timeout=10) as client:
            r = await client.get(f"{vram.OLLAMA}/api/ps")
            models = r.json().get("models") or []
    except (httpx.HTTPError, ValueError):
        return False          # cannot tell: do not take the card
    now = _dt.datetime.now(_dt.timezone.utc)
    for m in models:
        try:
            exp = _dt.datetime.fromisoformat(m["expires_at"])
        except (KeyError, ValueError):
            continue
        left = (exp - now).total_seconds()
        # Used within QUIET_SECONDS: busy. A model pinned "forever" (left is
        # years) says nothing about use, so it does not count either way.
        if KEEP_ALIVE - QUIET_SECONDS < left <= KEEP_ALIVE + 60:
            return False
    return True
