"""Save toner & trees (SAVER-12-21, Print Dammit part 3).

make(src, pages, out) builds a smaller copy of the chosen pages of a PDF:
  1. drops pages with no ink (blank / almost blank);
  2. trims lines that repeat at the top or bottom of most pages (URL, date, "Page x of y") except where they first
     appear, and trims empty margins;
  3. stacks the trimmed pieces top to bottom onto letter sheets at full size (never under 85 %), so 2-3 short
     pages share one sheet.
Nothing is redrawn: each piece is the original page placed as a form (text stays real text). The original file is
never changed. It reports the share of distinct words kept; under 98 % it refuses ("ok": False).
Checked 12-21 on pat with the papers in the print list (see saver_test.py in the scratchpad).
"""
import html
import re
import subprocess
from pathlib import Path

import pikepdf
from pikepdf import Rectangle

SHEET_W, SHEET_H, MARGIN, GAP = 612.0, 792.0, 24.0, 16.0
DPI = 36                       # ink map resolution; 1 px = 2 pt
DARK = 200                     # grey level counted as ink
EDGE = 0.15                    # header/footer zone: top or bottom 15 % of a page
MAX_PAGES = 60
MIN_SCALE = 0.85


def _words_by_page(src):
    """pdftotext -bbox-layout -> {page_no: [(norm_line, yMin, yMax, [(word, xMin, yMin, xMax, yMax)])]}, page sizes."""
    r = subprocess.run(["pdftotext", "-bbox-layout", "-l", str(MAX_PAGES), str(src), "-"],
                       capture_output=True, timeout=120)
    doc = r.stdout.decode("utf-8", "replace")
    pages, sizes = {}, {}
    for n, m in enumerate(re.finditer(r'<page width="([\d.]+)" height="([\d.]+)">(.*?)</page>', doc, re.S), 1):
        sizes[n] = (float(m[1]), float(m[2]))
        lines = []
        for lm in re.finditer(r'<line xMin="[\d.]+" yMin="([\d.]+)" xMax="[\d.]+" yMax="([\d.]+)">(.*?)</line>',
                              m[3], re.S):
            words = [(w[0], w[1], w[2], w[3], w[4]) for w in
                     ((html.unescape(x[5]), float(x[1]), float(x[2]), float(x[3]), float(x[4])) for x in
                      re.finditer(r'<word xMin="([\d.]+)" yMin="([\d.]+)" xMax="([\d.]+)" yMax="([\d.]+)">(.*?)</word>',
                                  lm[3], re.S))]
            text = " ".join(w[0] for w in words)
            norm = re.sub(r"\d+", "#", text.lower()).strip()
            if norm:
                lines.append((norm, float(lm[1]), float(lm[2]), words))
        pages[n] = lines
    return pages, sizes


def _ink_maps(src, tmp):
    """Grey 36 dpi raster per page -> {page_no: (width_px, height_px, bytes)}."""
    for old in tmp.glob("k-*.pgm"):
        old.unlink()
    subprocess.run(["pdftoppm", "-gray", "-r", str(DPI), "-l", str(MAX_PAGES), str(src), str(tmp / "k")],
                   capture_output=True, timeout=180)
    maps = {}
    for f in tmp.glob("k-*.pgm"):
        raw = f.read_bytes()
        m = re.match(rb"P5\s+(\d+)\s+(\d+)\s+(\d+)\s", raw)
        if m:
            maps[int(f.stem.split("-")[-1])] = (int(m[1]), int(m[2]), raw[m.end():])
        f.unlink()
    return maps


def _repeats(pages, sizes, chosen):
    """Normalised lines in the top/bottom zone on at least 60 % (and 2+) of the chosen pages."""
    seen = {}
    for n in chosen:
        h = sizes.get(n, (0, 0))[1] or 1
        for norm, y0, y1, _ in pages.get(n, []):
            if y1 < EDGE * h or y0 > (1 - EDGE) * h:
                seen.setdefault(norm, set()).add(n)
    need = max(2, int(0.6 * len(chosen) + 0.999))
    return {k for k, v in seen.items() if len(v) >= need and len(k) >= 3}


def _ink_box(w, h, px, masks):
    """(left, top, right, bottom) in px of the ink, ignoring masked row bands; None if no ink."""
    masked = bytearray(h)
    for a, b in masks:
        for r in range(max(0, a), min(h, b + 1)):
            masked[r] = 1
    rows = [r for r in range(h) if not masked[r] and any(v < DARK for v in px[r * w:(r + 1) * w])]
    if not rows:
        return None
    top, bot = rows[0], rows[-1]
    cols = [c for c in range(w) if any(px[r * w + c] < DARK for r in range(top, bot + 1) if not masked[r])]
    return cols[0], top, cols[-1], bot


def make(src, pages_wanted, out, tmp):
    """Build the saver copy. Returns {ok, before, after, kept, msg}."""
    src, out, tmp = Path(src), Path(out), Path(tmp)
    tmp.mkdir(parents=True, exist_ok=True)
    pdf = pikepdf.open(src)
    total = len(pdf.pages)
    if total > MAX_PAGES:
        return {"ok": False, "msg": f"This one is too long for the paper saver ({MAX_PAGES} pages at most)."}
    chosen = [n for n in (pages_wanted or range(1, total + 1)) if 1 <= n <= total]
    words, sizes = _words_by_page(src)
    inks = _ink_maps(src, tmp)
    reps = _repeats(words, sizes, chosen)
    first_rep = {}
    blocks, lost, all_words = [], set(), set()
    for n in chosen:
        page = pdf.pages[n - 1]
        mb = [float(v) for v in page.mediabox]
        pw, ph = mb[2] - mb[0], mb[3] - mb[1]
        lines = words.get(n, [])
        for _, _, _, ws in lines:
            all_words.update(w[0].lower() for w in ws if len(w[0]) > 1)
        if int(page.obj.get("/Rotate", 0)) % 360 or n not in inks:
            blocks.append((n, (mb[0], mb[1], mb[2], mb[3]), False))   # rotated or unreadable: whole page
            continue
        w, h, px = inks[n]
        k = h / ph   # px per pt
        masks = []
        for norm, y0, y1, _ in lines:   # top repeats (web address, date) stay once; bottom ones (page x of y, ads) go
            if norm in reps and (y0 > (1 - EDGE) * ph or first_rep.setdefault(norm, n) != n):
                masks.append((int(y0 * k) - 1, int(y1 * k) + 1))
        box = _ink_box(w, h, px, masks)
        if box is None:
            continue   # blank once the repeated lines are gone
        l, t, r, b = box
        pad = 6
        x0 = mb[0] + max(0.0, l / k - pad)
        x1 = mb[0] + min(pw, (r + 1) / k + pad)
        top_pt, bot_pt = max(0.0, t / k - pad), min(ph, (b + 1) / k + pad)
        y1, y0 = mb[3] - top_pt, mb[3] - bot_pt
        for _, _, _, ws in lines:   # words that fall outside the kept piece
            for word, _, wy0, _, wy1 in ws:
                cy = (wy0 + wy1) / 2
                if cy < top_pt or cy > bot_pt or any(a <= cy * k <= b2 for a, b2 in masks):
                    if not any(ly0 <= cy <= ly1 and nm in reps for nm, ly0, ly1, _ in lines):
                        lost.add((word.lower(), n))   # repeated junk lines don't count as lost words
        blocks.append((n, (x0, y0, x1, y1), True))
    before = len(chosen)
    if not blocks:
        return {"ok": False, "before": before, "msg": "Every page you picked looks blank."}
    lost_words = {wd for wd, _ in lost if len(wd) > 1}   # a cut word is fine if printed elsewhere
    gone = {wd for wd in lost_words if not _kept_elsewhere(wd, lost, words, chosen)}
    kept = 1.0 if not all_words else 1 - len(gone) / len(all_words)
    cut = [b for _, b, c in blocks if c]   # one shared left/right edge, so lines don't jump in and out
    if cut:
        gx0, gx1 = min(b[0] for b in cut), max(b[2] for b in cut)
        blocks = [(n, (gx0, b[1], gx1, b[3]) if c else b, c) for n, b, c in blocks]
    sheets, used = [], None
    W, H = SHEET_W - 2 * MARGIN, SHEET_H - 2 * MARGIN
    for n, (x0, y0, x1, y1), _ in blocks:
        bw, bh = x1 - x0, y1 - y0
        s = min(1.0, W / bw, H / bh)
        if used is not None:
            room = H - used - GAP
            s2 = min(s, room / bh) if room > 0 else 0
            if s2 >= s * MIN_SCALE:
                s = s2
            else:
                used = None
        if used is None:
            sheets.append([])
            used = -GAP
        top = SHEET_H - MARGIN - (used + GAP)
        cx = MARGIN + (W - bw * s) / 2
        sheets[-1].append((n, (x0, y0, x1, y1), Rectangle(cx, top - bh * s, cx + bw * s, top)))
        used += GAP + bh * s
    after = len(sheets)
    if after >= before:
        return {"ok": False, "before": before, "after": after, "kept": round(kept * 100, 1),
                "msg": "This one is already as small as it gets. Print it as it is."}
    if kept < 0.98:
        return {"ok": False, "before": before, "after": after, "kept": round(kept * 100, 1),
                "msg": "Couldn't save paper on this one without cutting words. Print it as it is."}
    new = pikepdf.new()
    for sheet in sheets:
        new.add_blank_page(page_size=(SHEET_W, SHEET_H))
        dest = new.pages[-1]
        for n, box, rect in sheet:
            sp = pdf.pages[n - 1]
            sp.trimbox = pikepdf.Array([*box])
            sp.cropbox = pikepdf.Array([*box])
            dest.add_overlay(sp, rect)
    new.save(out)
    return {"ok": True, "before": before, "after": after, "kept": round(kept * 100, 1),
            "msg": f"{before} pages fit on {after}. Saves {before - after} sheet{'s' if before - after != 1 else ''}."}


def _kept_elsewhere(wd, lost, words, chosen):
    """True if word wd is printed on some chosen page where it was not cut."""
    for n in chosen:
        if (wd, n) in lost:
            continue
        for _, _, _, ws in words.get(n, []):
            if any(w[0].lower() == wd for w in ws):
                return True
    return False
