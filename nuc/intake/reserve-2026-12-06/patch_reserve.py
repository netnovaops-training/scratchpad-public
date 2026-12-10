#!/usr/bin/env python3
"""patch_reserve.py (2026-12-06 autopilot, P2-API-novashare-reserve-disk-space-across-concurrent).

Patches app.py + resumable.py in the folder given as argv[1] (a sandbox copy first, the live copy only after the
sandbox test passed). Every replacement must match exactly once or nothing is written.
"""
import pathlib
import sys

root = pathlib.Path(sys.argv[1])


def sub(text, old, new, label):
    n = text.count(old)
    if n != 1:
        sys.exit(f"{label}: expected 1 match, found {n}; nothing written")
    return text.replace(old, new)


# ---------------------------------------------------------------- resumable.py
r = (root / "resumable.py").read_text()

r = sub(r, '''def _pieces(meta: dict) -> int:''', '''# P2-API-novashare-reserve-disk-space-across-concurrent (2026-12-06 autopilot): bytes the server has PROMISED but
# not yet written. Two parts:
# - INFLIGHT: multipart bodies (/upload /share /intake /capture) the gatekeeper let in that are still arriving.
#   Starlette spools the body AFTER the gatekeeper's free-space check, so before this two big posts at once both
#   passed the check and then both wrote. One uvicorn worker (Dockerfile CMD) = one process, so a plain module
#   int is the whole count; the gatekeeper adds before call_next and takes it off in finally.
# - promised_bytes(): unfinished /up uploads, size minus the blocks the .part file really holds (st_blocks).
#   Serial starts only touch() the .part, so before this several phone uploads each passed the free-space check
#   and filled the disk later during PUT. Parallel starts fallocate, so their blocks are already gone from
#   disk free and count ~0 here (no double count); a sparse fallback (EOPNOTSUPP) is counted, correctly.
#   Read from the staging files, not memory, so it survives a container restart.
# OUTCOME: sandbox test ~/sandbox/test_reserve.py (2 serial starts that together exceed free -> second 507;
# 2 concurrent multipart posts -> second 507 while the first is still sending). Old code: both cases let the
# second through (see the ticket's History for the run).
INFLIGHT = 0


def promised_bytes() -> int:
    """Bytes unfinished /up uploads (any person) still need on disk: declared size minus allocated blocks."""
    total = 0
    for p in STAGE.glob("*.json"):
        if p.name.endswith(".result.json"):
            continue
        part = p.with_suffix(".part")
        try:
            have = part.stat().st_blocks * 512
            size = int(json.loads(p.read_text()).get("size") or 0)
        except (OSError, ValueError, TypeError, AttributeError):
            continue          # finished (no .part) or a half-written meta file: nothing promised
        total += max(0, size - have)
    return total


def _pieces(meta: dict) -> int:''', "resumable promised_bytes")

r = sub(r, '''    uid = secrets.token_urlsafe(16)
    part, meta_p = _paths(uid)
    parallel = bool(body.get("parallel"))''', '''    # P2-API-novashare-reserve-disk-space-across-concurrent (2026-12-06): the A11 check above only sees today's
    # free space; this one also subtracts what other unfinished uploads and in-flight posts were promised. Placed
    # AFTER the resume branch on purpose: a resumed upload's own promise is already in promised_bytes(), so
    # checking it there would refuse a phone that is only picking up its own upload again.
    if shutil.disk_usage(STAGE).free < size + RESERVE + promised_bytes() + INFLIGHT:
        _say(f"start refused size={size} (space promised to other uploads)")
        raise HTTPException(507, "The server is short of space. Try again later.")
    uid = secrets.token_urlsafe(16)
    part, meta_p = _paths(uid)
    parallel = bool(body.get("parallel"))''', "resumable start check")

# ---------------------------------------------------------------- app.py
a = (root / "app.py").read_text()

old_gate_check = '''        if free is not None and declared and free < declared + resumable.RESERVE:
            return JSONResponse({"error": "The server is short of space. Try again later."}, status_code=507)
    if capture_door:'''
new_gate_check = '''        # P2-API-novashare-reserve-disk-space-across-concurrent (2026-12-06): also count what is already promised
        # (in-flight posts + unfinished /up uploads), then hold this body's bytes until the request is done.
        # Before: `free < declared + RESERVE` only, so two big posts at once both passed (body spools later).
        promised = resumable.promised_bytes() + resumable.INFLIGHT
        if free is not None and declared and free < declared + resumable.RESERVE + promised:
            return JSONResponse({"error": "The server is short of space. Try again later."}, status_code=507)
        resumable.INFLIGHT += declared
        try:
            return await _gate_rest(request, call_next, peer, write, capture_door)
        finally:
            resumable.INFLIGHT -= declared
    return await _gate_rest(request, call_next, peer, write, capture_door)


async def _gate_rest(request: Request, call_next, peer: str, write: bool, capture_door: bool):
    """Second half of gatekeeper (split 2026-12-06 so the space hold above can wrap it in try/finally).

    Unchanged logic: capture door, n8n token door, drop key, view-only level. Every return path is the same as
    before the split; test_gatekeeper.py / test_harden.py cover them.
    """
    if capture_door:'''
a = sub(a, old_gate_check, new_gate_check, "app gatekeeper")

(root / "resumable.py").write_text(r)
(root / "app.py").write_text(a)
print("patched", root)
