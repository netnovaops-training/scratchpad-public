"""Robin's garden photos (2026-12-17): zip -> tagged, shrunk WebP + index.json.

Jason: "Pull them out fill in the tags and shrink and compress to webp. Then give me a preview."
Input: the 195-JPG zip he sent through Novashare (it was filed as a comic; moved out first).
For each photo: read the date and camera from EXIF; ask gemma4 (vision, local Ollama) what it shows;
write a 1000 px WebP (quality 66, Jason: "keep it smaller") with NO EXIF (the originals carry GPS: his home), keywords in XMP;
and one index.json row. People photos are tagged "person" so the card backgrounds can skip them.
Usage: py -3.14 process.py <zip> <out-dir>
"""
import base64
import io
import json
import sys
import time
import urllib.request
import zipfile
from pathlib import Path

from PIL import Image, ImageOps

OLLAMA = "http://localhost:11434/api/chat"
MODEL = "gemma4:12b"
LONG = 1000
PROMPT = """Look at this photo from a home garden. Answer with JSON only, no other text:
{"kind": one of "flower","plant","tree","vegetable","dog","animal","yard","garden-item","person","other",
 "name": the plant or flower name if you can tell (common name), else the main subject in 1-3 words,
 "tags": 3-8 short lowercase tags (colours, subject, setting),
 "caption": one plain sentence describing the photo,
 "sharp": true if the main subject is in focus,
 "bright": true if it is well lit, not dark or murky,
 "people": true if any person or face is visible}"""


def ask(img):
    small = img.copy()
    small.thumbnail((640, 640))
    buf = io.BytesIO()
    small.save(buf, "JPEG", quality=85)
    body = json.dumps({"model": MODEL, "stream": False, "format": "json", "think": False,
                       "options": {"temperature": 0.1},
                       "messages": [{"role": "user", "content": PROMPT,
                                     "images": [base64.b64encode(buf.getvalue()).decode()]}]}).encode()
    req = urllib.request.Request(OLLAMA, body, {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=300) as r:
        txt = json.loads(r.read())["message"]["content"]
    return json.loads(txt)


def exif_info(img):
    e = img.getexif()
    sub = e.get_ifd(0x8769)
    date = sub.get(36867) or e.get(306) or ""
    cam = " ".join(x for x in (e.get(271), e.get(272)) if x).strip()
    return {"taken": str(date), "camera": cam, "had_gps": bool(e.get_ifd(0x8825))}


def xmp(tags):
    li = "".join(f"<rdf:li>{t}</rdf:li>" for t in tags if t.replace(" ", "").replace("-", "").isalnum())
    return (f'<x:xmpmeta xmlns:x="adobe:ns:meta/"><rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#">'
            f'<rdf:Description xmlns:dc="http://purl.org/dc/elements/1.1/"><dc:subject><rdf:Bag>{li}</rdf:Bag>'
            f'</dc:subject></rdf:Description></rdf:RDF></x:xmpmeta>').encode()


def main(zpath, out):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    idx_path = out / "index.json"
    index = json.loads(idx_path.read_text()) if idx_path.exists() else {}
    with zipfile.ZipFile(zpath) as z:
        names = [n for n in z.namelist() if n.lower().endswith((".jpg", ".jpeg"))]
        for i, n in enumerate(sorted(names), 1):
            stem = f"robin-{i:03d}"
            if stem in index:
                continue
            t0 = time.time()
            with z.open(n) as f:
                img = Image.open(io.BytesIO(f.read()))
                info = exif_info(img)
                img = ImageOps.exif_transpose(img).convert("RGB")
            try:
                tag = ask(img)
            except Exception as exc:  # noqa: BLE001 -- untagged photo is kept, marked for a retry
                tag = {"kind": "other", "name": "", "tags": [], "caption": "", "error": str(exc)[:120]}
            w, h = img.size
            img.thumbnail((LONG, LONG), Image.LANCZOS)
            tags = [str(t).lower()[:30] for t in (tag.get("tags") or [])][:8]
            kw = [tag.get("kind") or "other"] + ([str(tag["name"]).lower()] if tag.get("name") else []) + tags
            img.save(out / f"{stem}.webp", "WEBP", quality=66, method=6, xmp=xmp(kw))
            index[stem] = {"source_name": n, "orig_px": [w, h], **info, **tag,
                           "bytes": (out / f"{stem}.webp").stat().st_size}
            idx_path.write_text(json.dumps(index, indent=1))
            print(f"{i}/{len(names)} {stem} {tag.get('kind')} {tag.get('name')!s:.30} {time.time()-t0:.1f}s", flush=True)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
