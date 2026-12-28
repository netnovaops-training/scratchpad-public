"""rebuild.py (12-22, Jason: "we make MD files that we reconstruct into our own PDFs"): the .md is the master copy; a PDF is only ever built from it on request.
like  = laid out like the original: every line sits where it was, in crisp real text, over the page's own lines and logos (text wiped from the picture).
clean = the same words in our own tidy design: headings, lists, tables.
Also: fix(), which repairs the laptop's structured .md with the Pi's own reading (the laptop reader sometimes swaps words inside a heading)."""
import base64
import csv
import html
import io
import re
from pathlib import Path

E = html.escape
CSP = "<meta http-equiv=Content-Security-Policy content=\"default-src 'none'; style-src 'unsafe-inline'; img-src data:\">"   # nothing in a scanned page can load or run anything
bag = lambda s: "".join(sorted(re.sub(r"[^a-z0-9]", "", s.lower())))   # noqa: E731


BUL = re.compile(r"^(?:[•¢«»*·°▪●◦©®]|[eoO](?= [A-Z]))\s+")   # what OCR makes of a round bullet
WIDE = {**{c: .278 for c in " ijlIft.,:;!|'/\\()[]"}, **{c: .333 for c in "r-\"*"}, **{c: .5 for c in "cksvxyzJ"}, **{c: .722 for c in "CDHNRUwK&"}, **{c: .667 for c in "ABEPSVXY"}, **{c: .778 for c in "GOQ"}, "m": .833, "M": .833, "W": .944, "%": .889, "@": 1.015, "T": .611, "F": .611, "Z": .611, "L": .556}


def fit(q):
    """Letter size from the line's own width (Arial widths), kept close to the measured height, so neighbouring lines come out the same size."""
    n = sum(WIDE.get(c, .556) for c in q["text"]) or 1
    return max(q["size"] * 1.0, min(q["size"] * 1.62, q["w"] / n))


def lines_of(tsv):
    """tesseract .tsv -> [{x,y,w,h,text,conf}] per text line, top to bottom, plus page size."""
    rows, W, H = {}, 0, 0
    for r in csv.DictReader(io.StringIO(Path(tsv).read_text(encoding="utf-8", errors="replace")), delimiter="\t", quoting=csv.QUOTE_NONE):
        try:
            x, y, w, h, c = (int(float(r[k])) for k in ("left", "top", "width", "height", "conf"))
        except (ValueError, TypeError, KeyError):
            continue
        if r["level"] == "1":
            W, H = w, h
        t = (r.get("text") or "").strip()
        if r["level"] == "5" and t and c >= 25:
            rows.setdefault((r["block_num"], r["par_num"], r["line_num"]), []).append((x, y, w, h, t, c))
    out = []
    for ws in rows.values():
        ws.sort()
        parts, cur = [], [ws[0]]   # a wide gap inside a line = separate columns or table cells: keep them apart
        for a, b in zip(ws, ws[1:]):
            if b[0] - (a[0] + a[2]) > 2.2 * max(a[3], b[3]):
                parts.append(cur)
                cur = []
            cur.append(b)
        for p in parts + [cur]:
            x, y = p[0][0], min(q[1] for q in p)
            hs = sorted(q[3] for q in p if re.search(r"[A-Za-z0-9]", q[4])) or [p[0][3]]
            out.append({"x": x, "y": y, "w": p[-1][0] + p[-1][2] - x, "h": max(q[1] + q[3] for q in p) - y, "size": hs[len(hs) // 2], "text": BUL.sub("• ", " ".join(q[4] for q in p)), "conf": sum(q[5] for q in p) // len(p)})
    return sorted(out, key=lambda q: (q["y"], q["x"])), W, H


def wiped(img, L):
    """The page picture with the text painted over in the colour around it, so only rules, boxes, logos and photos are left. Small JPEG bytes."""
    from PIL import Image, ImageDraw, ImageStat
    im = Image.open(img).convert("RGB")
    d = ImageDraw.Draw(im)
    for q in L:
        p = max(2, q["h"] // 8)
        x0, y0, x1, y1 = max(0, q["x"] - p), max(0, q["y"] - p), min(im.width, q["x"] + q["w"] + p), min(im.height, q["y"] + q["h"] + p)
        if x1 <= x0 or y1 <= y0:
            continue
        box = im.crop((x0, y0, x1, y1))
        g = sorted(box.convert("L").getdata())
        cut = g[int(len(g) * .7)]   # most of a text box is background
        bg = ImageStat.Stat(box, box.convert("L").point(lambda v: 255 if abs(v - cut) < 14 else 0)).median
        q["ink"] = "#fff" if sum(bg) / 3 < 110 else "#111"
        d.rectangle((x0, y0, x1, y1), fill=tuple(int(v) for v in bg))
    im.thumbnail((1700, 2200))
    b = io.BytesIO()
    im.save(b, "JPEG", quality=80)
    return b.getvalue()


def page_size(W, H, words):
    """Inches: a business card, a sideways page or a normal page, from the picture's own shape."""
    r = W / max(1, H)
    if words < 70 and (1.45 <= r <= 2.05 or 1.45 <= 1 / r <= 2.05):
        return (3.5, round(3.5 / r, 3)) if r > 1 else (2, round(2 / r, 3))
    return (11, round(11 / r, 3)) if r > 1.1 else (8.5, round(8.5 / r, 3))


def like(pages):
    """pages = [(picture, tsv)] -> HTML, one sheet per page, each at its own size."""
    css, out = [], []
    for i, (img, tsv) in enumerate(pages, 1):
        L, W, H = lines_of(tsv)
        if not L or not W:
            return ""
        w, h = page_size(W, H, sum(len(q["text"].split()) for q in L))
        back = f'<image href="data:image/jpeg;base64,{base64.b64encode(wiped(img, L)).decode()}" width="{W}" height="{H}" preserveAspectRatio="none"/>' if img else ""   # text-only scans have no picture
        css.append(f"@page s{i}{{size:{w}in {h}in;margin:0}}.s{i}{{page:s{i};width:{w}in;height:{h - .01}in}}")
        t = "".join(f'<text x="{q["x"]}" y="{q["y"] + q["h"] * .79:.0f}" font-size="{fit(q):.1f}" textLength="{q["w"]}" lengthAdjust="spacingAndGlyphs" fill="{q.get("ink", "#111")}">{E(q["text"])}</text>' for q in L)
        out.append(f'<div class="s s{i}"><svg viewBox="0 0 {W} {H}" width="100%" height="100%" preserveAspectRatio="none">{back}{t}</svg></div>')
    return f"<!doctype html><html lang=en><meta charset=utf-8>{CSP}<title>Document</title>" + "<style>body{margin:0;font-family:'Liberation Sans',Arial,sans-serif}.s{overflow:hidden;break-after:page}.s:last-child{break-after:auto}svg{display:block}" + "".join(css) + "</style><body>" + "".join(out) + "</body></html>"


URL = re.compile(r"(?<![\w@/.])(?:https?://|www\.)[A-Za-z0-9][A-Za-z0-9._~:/?#@!$&()*+,;=%-]{2,500}")


def inline(t):
    """Text of one line -> HTML. Links are found in the raw text, checked by notes.href(), and address and label are escaped separately; everything else is escaped, quotes included."""
    import notes
    out, at = [], 0
    bold = lambda x: re.sub(r"\*\*([^*]{1,500})\*\*", r"<b>\1</b>", E(x, quote=True))   # noqa: E731
    for m in URL.finditer(t[:20000]):
        raw = m[0].rstrip(".,;:!?)")
        u = notes.href(raw)
        if u:
            out += [bold(t[at:m.start()]), f'<a href="{E(u, quote=True)}">{E(raw, quote=True)}</a>']
            at = m.start() + len(raw)
    return "".join(out) + bold(t[at:])


def to_html(md):
    """Small safe Markdown -> HTML: headings, lists, numbered lists, tables, rules, paragraphs. Every value is escaped."""
    out, L, i = [], md.replace("\r\n", "\n").split("\n"), 0
    while i < len(L):
        s = L[i].rstrip()
        if not s.strip() or s.strip().startswith("<!--"):
            i += 1
        elif m := re.match(r"(#{1,6})\s+(.*)", s):
            n = min(3, len(m[1]))
            out.append(f"<h{n}>{inline(m[2])}</h{n}>")
            i += 1
        elif s.lstrip().startswith("|") and i + 1 < len(L) and re.fullmatch(r"\s*\|[\s:|-]+\|?\s*", L[i + 1]):
            cells = lambda r: [c.strip() for c in r.strip().strip("|").split("|")]   # noqa: E731
            rows, i2 = [], i + 2
            while i2 < len(L) and L[i2].lstrip().startswith("|"):
                rows.append(cells(L[i2]))
                i2 += 1
            num = lambda c: ' class="n"' if re.fullmatch(r"[$€£]?\s?[\d,.]+%?", c) else ""   # noqa: E731
            out.append("<table><thead><tr>" + "".join(f"<th>{inline(c)}</th>" for c in cells(s)) + "</tr></thead><tbody>" + "".join("<tr>" + "".join(f"<td{num(c)}>{inline(c)}</td>" for c in r) + "</tr>" for r in rows) + "</tbody></table>")
            i = i2
        elif re.match(r"\s*([-*•]|\d+[.)])\s+", s):
            tag, items = ("ol" if re.match(r"\s*\d", s) else "ul"), []
            while i < len(L) and (m := re.match(r"\s*([-*•]|\d+[.)])\s+(.*)", L[i])):
                items.append(m[2])
                i += 1
            out.append(f"<{tag}>" + "".join(f"<li>{inline(x)}</li>" for x in items) + f"</{tag}>")
        elif re.fullmatch(r"\s*(-{3,}|\*{3,}|_{3,})\s*", s):
            out.append("<hr>")
            i += 1
        else:
            p = []
            while i < len(L) and L[i].strip() and not re.match(r"\s*(#{1,6}\s|\||[-*•]\s|\d+[.)]\s)", L[i]):
                p.append(L[i].strip())
                i += 1
            if not p:
                p, i = [s.strip()], i + 1
            out.append("<p>" + "<br>".join(inline(x) for x in p) + "</p>")
    return "\n".join(out)


CLEAN = """@page{size:Letter;margin:.85in .95in;@bottom-center{content:counter(page) " of " counter(pages);font:9pt Carlito,sans-serif;color:#444}}
body{margin:0;color:#000;font:11.5pt/1.5 Carlito,Calibri,sans-serif;overflow-wrap:break-word}h1,h2,h3{line-height:1.2;break-after:avoid;text-wrap:balance}h1{font:700 23pt/1.15 Caladea,Cambria,serif;margin:0 0 14pt;padding-bottom:8pt;border-bottom:2pt solid #000}
h2{font-size:14.5pt;margin:18pt 0 5pt}h3{font-size:12pt;margin:12pt 0 3pt}p{margin:0 0 8pt;text-wrap:pretty}ul,ol{margin:0 0 10pt;padding-left:18pt}li{margin:2.5pt 0;break-inside:avoid;text-wrap:pretty}
table{border-collapse:collapse;width:100%;margin:6pt 0 12pt;break-inside:auto}th{text-align:left;border-bottom:1.5pt solid #000;padding:5pt 8pt 5pt 0}td{border-bottom:.6pt solid #999;padding:5pt 8pt 5pt 0;vertical-align:top}tr{break-inside:avoid}.n{font-variant-numeric:tabular-nums}a{color:#000}hr{border:0;border-top:1pt solid #999;margin:12pt 0}"""


def clean(title, md):
    body = to_html(md)
    if not re.match(r"\s*<h1", body):
        first = re.match(r"\s*<h[23]>(.*?)</h[23]>", body)
        body = re.sub(r"^\s*<h[23]>(.*?)</h[23]>", r"<h1>\1</h1>", body, count=1) if first else f"<h1>{E(title)}</h1>\n{body}"
    return f"<!doctype html><html lang=en><meta charset=utf-8>{CSP}<title>{E(title)}</title><style>{CLEAN}</style><body>{body}</body></html>"


def fix(md, text):
    """Laptop .md + the Pi's plain reading -> (repaired .md, words the two readers disagree on). A line made of the same letters in another order takes the Pi's order."""
    src = {}
    for l in text.splitlines():
        l = BUL.sub("", re.sub(r"\s+", " ", l).strip()).strip(" •*-·")
        if len(l) > 3:
            src.setdefault(bag(l), l)
    out = []
    for l in md.splitlines():
        m = re.match(r"(\s*(?:#{1,6}\s+|[-*•]\s+|\d+[.)]\s+)?)(.*)", l)
        body = m[2].strip()
        good = src.get(bag(re.sub(r"\\([_*&#])", r"\1", body))) if len(bag(body)) > 4 and "|" not in body else None
        good = re.sub(r"^[^\w$(\[\"']+", "", good) if good else good
        out.append(m[1] + good if good and good != body else re.sub(r"\\([_*&#])", r"\1", l))
    w = lambda s: set(re.findall(r"[a-z]{4,}|\d[\d,.:/-]*\d|\d", s.lower()))   # noqa: E731
    a, b = w("\n".join(out)), w(text)
    return "\n".join(out).strip(), sorted(a - b)[:20], len(a & b) / max(1, len(b))
