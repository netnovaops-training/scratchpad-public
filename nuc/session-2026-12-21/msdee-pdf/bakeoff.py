#!/usr/bin/env python3
"""bakeoff.py (2026-12-21, ticket 1412): pick the PDF shrink+OCR engine by measuring, not guessing.

Runs INSIDE a throwaway paperless-ngx container (it has ocrmypdf, qpdf, poppler, ImageMagick) on the NUC, on the
internal docker network "bakeoff" where a login-free throwaway Stirling ("stirling-bakeoff", same image digest as
the live one) answers. Inputs: /w/in/{small,book,magazine,scan}.pdf; outputs: /w/out/<engine>-<file>.pdf and
/w/results.json. Nothing outside ~/sandbox/bakeoff-1412 is touched; originals are copies.

Engines (closest matching settings, both "keep existing text, OCR only pages without text"):
  ocrmypdf-O2 / ocrmypdf-O3 : ocrmypdf --skip-text --optimize 2|3 --output-type pdf  (= Paperless's engine)
  stirling-L5 / stirling-L8 : Stirling /api/v1/misc/ocr-pdf (ocrType=skip-text) then /api/v1/misc/compress-pdf
Measured: seconds, bytes, pages, text chars, OCR word recall on the scan (vs scan.truth.txt), and quality as
ImageMagick SSIM of pages 1 and middle rendered at 100 dpi against the input.
Usage: python3 bakeoff.py            Outcome: see results.json / the ticket 1412 table.
"""
import json
import os
import re
import subprocess
import time
import urllib.request
import uuid

IN, OUT = "/w/in", "/w/out"
STIRLING = "http://stirling-bakeoff:8080"
FILES = ["small", "book", "magazine", "scan"]


def sh(*cmd, timeout=1800):
    """Run a command, return stdout text; raise on failure so a broken engine shows as an error, not a win."""
    return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, check=True).stdout


def pages(p):
    """Page count from pdfinfo."""
    return int(re.search(r"Pages:\s+(\d+)", sh("pdfinfo", p)).group(1))


def text(p):
    """All extractable text (what search will see)."""
    return sh("pdftotext", p, "-")


def recall(got, truth):
    """Share of the truth's words (4+ letters) found in the output text: a plain OCR accuracy number."""
    words = set(re.findall(r"[a-z]{4,}", truth.lower()))
    have = set(re.findall(r"[a-z]{4,}", got.lower()))
    return round(len(words & have) / max(1, len(words)), 3)


def ssim(a, b, page):
    """SSIM of one page rendered at 100 dpi, original vs shrunk (1.0 = identical)."""
    ra, rb = f"/tmp/a{page}", f"/tmp/b{page}"
    sh("pdftoppm", "-r", "100", "-f", str(page), "-l", str(page), "-singlefile", "-png", a, ra)
    sh("pdftoppm", "-r", "100", "-f", str(page), "-l", str(page), "-singlefile", "-png", b, rb)
    # No ImageMagick in the paperless image (tried 12-21: 'compare' not found), so SSIM is computed here:
    # grayscale, 8x8 blocks, standard constants, mean over blocks.
    import numpy as np
    from PIL import Image
    a_img = Image.open(ra + ".png").convert("L")
    b_img = Image.open(rb + ".png").convert("L").resize(a_img.size)
    x = np.asarray(a_img, dtype=np.float64)
    y = np.asarray(b_img, dtype=np.float64)
    h, w = (x.shape[0] // 8) * 8, (x.shape[1] // 8) * 8
    x = x[:h, :w].reshape(h // 8, 8, w // 8, 8).swapaxes(1, 2).reshape(-1, 64)
    y = y[:h, :w].reshape(h // 8, 8, w // 8, 8).swapaxes(1, 2).reshape(-1, 64)
    mx, my = x.mean(1), y.mean(1)
    vx, vy = x.var(1), y.var(1)
    cxy = ((x - mx[:, None]) * (y - my[:, None])).mean(1)
    c1, c2 = (0.01 * 255) ** 2, (0.03 * 255) ** 2
    s = ((2 * mx * my + c1) * (2 * cxy + c2)) / ((mx ** 2 + my ** 2 + c1) * (vx + vy + c2))
    return round(float(s.mean()), 4)


def post(path, src, fields, dst):
    """multipart POST of one PDF to Stirling, save the returned PDF."""
    b = uuid.uuid4().hex
    body = b""
    for k, v in fields.items():
        body += f'--{b}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode()
    body += (f'--{b}\r\nContent-Disposition: form-data; name="fileInput"; filename="x.pdf"\r\n'
             f"Content-Type: application/pdf\r\n\r\n").encode() + open(src, "rb").read() + f"\r\n--{b}--\r\n".encode()
    req = urllib.request.Request(STIRLING + path, body, {"Content-Type": f"multipart/form-data; boundary={b}"})
    with urllib.request.urlopen(req, timeout=1800) as r:
        data = r.read()
    if not data.startswith(b"%PDF"):
        raise RuntimeError(f"{path} returned non-PDF ({len(data)} bytes)")
    open(dst, "wb").write(data)


def ocrmypdf(level):
    def run(src, dst):
        sh("ocrmypdf", "--skip-text", "--optimize", str(level), "--output-type", "pdf", "--jobs", "4",
           "-l", "eng", "-q", src, dst)
    return run


def stirling(level):
    def run(src, dst):
        mid = dst + ".ocr.pdf"
        post("/api/v1/misc/ocr-pdf", src, {"languages": "eng", "ocrType": "skip-text", "ocrRenderType": "sandwich"},
             mid)
        post("/api/v1/misc/compress-pdf", mid, {"optimizeLevel": str(level)}, dst)
        os.remove(mid)
    return run


ENGINES = {"ocrmypdf-O2": ocrmypdf(2), "ocrmypdf-O3": ocrmypdf(3),
           "stirling-L5": stirling(5), "stirling-L8": stirling(8)}


def main():
    os.makedirs(OUT, exist_ok=True)
    truth = open(f"{IN}/scan.truth.txt").read()
    rows = []
    for f in FILES:
        src = f"{IN}/{f}.pdf"
        n = pages(src)
        base = {"file": f, "pages_in": n, "bytes_in": os.path.getsize(src), "chars_in": len(text(src))}
        for name, run in ENGINES.items():
            dst = f"{OUT}/{name}-{f}.pdf"
            row: dict = dict(base, engine=name)
            t = time.monotonic()
            try:
                run(src, dst)
                row["seconds"] = round(time.monotonic() - t, 1)
                sh("qpdf", "--check", dst)
                out = text(dst)
                row.update(bytes_out=os.path.getsize(dst), pages_out=pages(dst), chars_out=len(out),
                           ssim_p1=ssim(src, dst, 1), ssim_mid=ssim(src, dst, max(1, n // 2)))
                row["saved_pct"] = round(100 * (1 - row["bytes_out"] / row["bytes_in"]), 1)
                if f == "scan":
                    row["ocr_recall"] = recall(out, truth)
            except Exception as e:  # noqa: BLE001 - a failing engine is a result, recorded and shown
                row["error"] = f"{type(e).__name__}: {str(e)[:200]}"
            rows.append(row)
            print(json.dumps(row), flush=True)
    json.dump(rows, open("/w/results.json", "w"), indent=1)


if __name__ == "__main__":
    main()
