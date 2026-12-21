"""Near-same tag photos: a re-shot tag has new bytes, so the sha256 check (beds/tagqueue.py front_hash)
misses it. This gives each photo a difference hash (dHash) and groups photos whose hashes are close.
Ticket P2-DB-garden-drop-tag-pipeline-part-2, Plan step 1. Pillow only; no model, no network.

    dhash(path_or_image, size=16) -> int      # size*size bits
    distance(a, b) -> int                     # Hamming distance (bits that differ)
    group(hashes, cut) -> list[list[int]]     # indexes, first photo of each group = the one kept

OUTCOME, 2026-12-10 (measured, 20 normal + 20 hard made-up tags, each re-shot once with synth.damage):
the photo hash DOES NOT WORK for tags. Same tag re-shot: mean 17 of 64 bits apart (max 24); two
DIFFERENT tags: as close as 3 bits (mean 19). At 16x16: re-shot mean 121/256, different min 38. All
tags are a white card on soil, and a re-shot changes framing and tilt, so no cut-off separates them.
Do not wire dhash() into the queue. Kept only so nobody tries it again.
USE text_key() INSTEAD: the barcode the reader got (gemma4:12b read 40/40 made-up barcodes right),
else name + size + vendor normalised. Nothing is ever deleted: later members of a group are marked
'copy of #first' by the caller.
"""
import re
from pathlib import Path

from PIL import Image, ImageOps


def dhash(img: "str | Path | Image.Image", size: int = 16) -> int:
    """Difference hash: grey, (size+1) x size, one bit per 'left pixel brighter than right'.
    autocontrast first, so a darker or lighter re-shot of the same tag gives nearly the same bits."""
    im = img if isinstance(img, Image.Image) else Image.open(img)
    g = ImageOps.autocontrast(ImageOps.exif_transpose(im).convert("L"), cutoff=2)
    g = g.resize((size + 1, size), Image.LANCZOS)
    px = list(g.getdata())
    bits = 0
    for row in range(size):
        for col in range(size):
            a, b = px[row * (size + 1) + col], px[row * (size + 1) + col + 1]
            bits = (bits << 1) | (a > b)
    return bits


def distance(a: int, b: int) -> int:
    """How many bits differ between two hashes."""
    return (a ^ b).bit_count()


def group(hashes: list[int], cut: int) -> list[list[int]]:
    """Group photo indexes whose hash is within `cut` bits of the group's FIRST photo (not of any
    member, so a chain of small changes never pulls two different tags together). Order kept."""
    groups: list[list[int]] = []
    for i, h in enumerate(hashes):
        for g in groups:
            if distance(hashes[g[0]], h) <= cut:
                g.append(i)
                break
        else:
            groups.append([i])
    return groups


def text_key(fields: dict) -> str:
    """The duplicate key of one read tag: 'bc:<digits>' when a barcode was read (leading zeros
    dropped, so UPC-A and EAN-13 of one code match, as in ocr_eval.same), else 'nm:<name|size|vendor>'
    with case, spaces and punctuation removed. Empty when nothing useful was read (never grouped)."""
    bc = re.sub(r"\D", "", fields.get("barcode") or "").lstrip("0")
    if len(bc) >= 8:
        return "bc:" + bc
    parts = [re.sub(r"[^a-z0-9]", "", (fields.get(k) or "").lower()) for k in ("name", "size", "vendor")]
    return "nm:" + "|".join(parts) if parts[0] else ""


def keys(fields: dict) -> list[str]:
    """Every duplicate key of one read tag: the barcode key and the name key, whichever exist."""
    out = [k for k in (text_key(fields), text_key(dict(fields, barcode=""))) if k]
    return list(dict.fromkeys(out))


def group_by_text(read: list[dict]) -> list[list[int]]:
    """Group read tags (list of field dicts, upload order): a tag joins the first group that shares
    ANY key with it (barcode or name+size+vendor), so a copy whose barcode was missed still joins.
    Tags with no key stay alone. Tested 2026-12-10: test_neardup.py 8/8."""
    first: dict[str, list[int]] = {}
    groups: list[list[int]] = []
    for i, f in enumerate(read):
        ks = keys(f)
        hit = next((first[k] for k in ks if k in first), None)
        if hit is None:
            hit = [i]
            groups.append(hit)
        else:
            hit.append(i)
        for k in ks:
            first.setdefault(k, hit)
    return groups
