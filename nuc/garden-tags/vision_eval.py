"""Vision-only arm of the tag-reader test (ticket P2-DB-garden-drop-tag-pipeline-part-1, Plan step 2).

  python vision_eval.py TAGS_DIR MODEL [--sides front|both]

Sends each made-up tag (synth.py) straight to a local Ollama vision model with the branch's own
prompt and JSON shape (tagocr.SYSTEM / USER / SCHEMA), one tag at a time, and scores the five fields
with ocr_eval.same (close = 85% alike; size and barcode exact). No OCR service is used: this measures
what the vision model reads on its own, which is the "hard tag" fallback in tagocr.read_tag.

Outcome is recorded on the ticket's History, not here.
"""
import base64
import json
import sys
import time
from pathlib import Path

import httpx

from plantai import ocr_eval, tagocr

OLLAMA = "http://127.0.0.1:11434"


def ask(model: str, images: list[bytes]) -> tuple[dict, float]:
    """One reading: (fields, seconds). Same body as plantai.llm.ask, without its sqlite cache."""
    body = {"model": model, "stream": False, "format": tagocr.SCHEMA, "keep_alive": "10m",
            "messages": [{"role": "system", "content": tagocr.SYSTEM},
                         {"role": "user", "content": tagocr.USER,
                          "images": [base64.b64encode(i).decode() for i in images]}],
            "options": {"temperature": 0, "num_ctx": 8192, "num_predict": 512}}
    if model.startswith("gemma"):
        body["think"] = False
    t = time.monotonic()
    r = httpx.post(OLLAMA + "/api/chat", json=body, timeout=600).json()
    took = time.monotonic() - t
    try:
        out = json.loads(r["message"]["content"])
    except (KeyError, ValueError, TypeError):
        out = {}
    return {k: str(out.get(k, "") or "").strip() for k in ocr_eval.FIELDS}, took


def main() -> None:
    """Score MODEL over every tag in TAGS_DIR and print a one-model table plus the misses."""
    tags, model = Path(sys.argv[1]), sys.argv[2]
    sides = ["front", "back"] if "--sides" in sys.argv and sys.argv[-1] == "both" else ["front"]
    truth = json.loads((tags / "truth.json").read_text(encoding="utf-8"))
    close = dict.fromkeys(ocr_eval.FIELDS, 0)
    full, secs, misses = 0, [], []
    for t in truth:
        imgs = [(tags / t["dir"] / f"{s}.jpg").read_bytes() for s in sides]
        got, took = ask(model, imgs)
        secs.append(took)
        ok_all = True
        for f in ocr_eval.FIELDS:
            c = ocr_eval.same(f, got[f], t[f])[1]
            close[f] += c
            ok_all &= c
            if not c:
                misses.append(f"{t['dir']} {f}: read {got[f]!r}, printed {t[f]!r}")
        full += ok_all
        print(f"{t['dir']}: {took:.1f}s {'OK' if ok_all else 'miss'}", flush=True)
    n = len(truth)
    warm = secs[1:] or secs
    print(json.dumps({"model": model, "sides": sides, "n": n,
                      "close_pct": {k: round(100 * v / n, 1) for k, v in close.items()},
                      "item_pct": round(100 * full / n, 1),
                      "s_per_tag_warm": round(sum(warm) / len(warm), 1),
                      "s_first": round(secs[0], 1)}))
    print("\n".join(misses[:15]))


if __name__ == "__main__":
    main()
