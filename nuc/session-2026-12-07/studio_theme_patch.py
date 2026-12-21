"""Patch the Pi studio (~/studio-mcp/server.py): md_to_pdf(..., theme="ticket") = a colour page (2026-12-07).

Jason 12-07 on the closed-ticket PDFs: "Please make it colorful", like the CVE starter pack artifact (lavender,
violet, claret, green). Only a NAMED theme is allowed (fixed CSS kept in server.py), never caller CSS: the Markdown
is still sanitized the same way and style= attributes are still stripped, so a ticket can never style or fetch.
Pandoc fenced divs / bracketed spans carry classes (::: hero, [P1]{.chip .p1}); the theme CSS styles those classes.
No theme = the old page byte for byte (same job id, same cache, printBackground not sent).
"""
import pathlib
import shutil

p = pathlib.Path.home() / "studio-mcp/server.py"
shutil.copy2(p, p.with_name("server.py.before-theme-2026-12-07"))
s = p.read_text()

THEME = r'''

# 2026-12-07 (Jason: closed-ticket PDFs "colorful", like the CVE starter pack artifact): named page themes. Fixed CSS
# only; a caller picks a name, never sends CSS. Colours = the site's lavender set (violet #5b3fd6, claret #a3123d,
# green #1d6b45, amber, teal). Fonts are what the Gotenberg image has offline (Carlito, Liberation, DejaVu).
THEMES = {"ticket": (
    '@page{size:Letter;margin:12mm 13mm 14mm}*{box-sizing:border-box}'
    'body{margin:0;font:10.5pt/1.5 Carlito,"Liberation Sans","DejaVu Sans",sans-serif;color:#1f1a2e;'
    '-webkit-print-color-adjust:exact;print-color-adjust:exact}p{margin:0 0 6px}a{color:#5b3fd6}'
    'code{font-family:"DejaVu Sans Mono",monospace;font-size:.86em;background:#efeafd;padding:0 3px;border-radius:3px}'
    '.hero{background:linear-gradient(120deg,#4a2fc0 0%,#7b45d6 55%,#c2417f 100%);color:#fff;border-radius:14px;'
    'padding:16px 22px 14px;margin:0 0 14px}.hero h1{font-size:21pt;line-height:1.12;margin:2px 0 10px;color:#fff}'
    '.hero p{margin:0}.eyebrow{font-size:8.5pt;letter-spacing:.12em;text-transform:uppercase;font-weight:700;opacity:.92}'
    '.chip{display:inline-block;font-size:8.5pt;font-weight:700;padding:2px 10px;border-radius:999px;margin:0 5px 4px 0;'
    'background:rgba(255,255,255,.18);color:#fff;border:1px solid rgba(255,255,255,.4)}'
    '.chip.p1{background:#ffd9e2;color:#a3123d;border-color:#ffd9e2}.chip.p2{background:#ffe8c4;color:#8a4b00;'
    'border-color:#ffe8c4}.chip.p3{background:#e6defa;color:#4a2fc0;border-color:#e6defa}'
    '.chip.ok{background:#d3f5e2;color:#1d6b45;border-color:#d3f5e2}'
    'h2{font-size:12.5pt;margin:0 0 6px;color:#4a2fc0}h3{font-size:9.5pt;margin:0 0 4px;text-transform:uppercase;'
    'letter-spacing:.07em}.changed{background:#eafaf1;border:1px solid #bfe9d2;border-left:6px solid #1d6b45;'
    'border-radius:10px;padding:11px 16px 8px;margin:0 0 12px}.changed h2{color:#1d6b45}'
    '.notes{background:#fff5df;border:1px solid #f4dca6;border-left:6px solid #d48806;border-radius:10px;'
    'padding:11px 16px 8px;margin:0 0 12px}.notes h2{color:#8a5a00}.notes ul{margin:0;padding-left:18px}'
    '.grid{display:grid;grid-template-columns:1fr 1fr;gap:10px;margin:0 0 10px}'
    '.card{background:#f7f4fe;border:1px solid #e1d9f5;border-top:4px solid #5b3fd6;border-radius:10px;'
    'padding:9px 14px 6px;break-inside:avoid;margin:0 0 10px}.grid .card{margin:0}'
    '.card.problem{border-top-color:#a3123d}.card.problem h3{color:#a3123d}'
    '.card.done{border-top-color:#1d6b45}.card.done h3{color:#1d6b45}.card.plan h3{color:#4a2fc0}'
    '.card.files{border-top-color:#0e7490;background:#f0f9fb;border-color:#cdeaf0}.card.files h3{color:#0e7490}'
    '.log{margin:14px 0 0}.log ul{list-style:none;margin:0 0 0 6px;padding:0;border-left:2px solid #ddd4f3}'
    '.log li{position:relative;padding:2px 0 4px 16px;font-size:9.5pt;break-inside:avoid}'
    '.log li::before{content:"";position:absolute;left:-7px;top:6px;width:12px;height:12px;border-radius:50%;'
    'background:#7b45d6;border:2px solid #fff}.log li:last-child::before{background:#1d6b45}'
    '.btn{display:inline-block;background:#5b3fd6;color:#fff;text-decoration:none;padding:6px 14px;border-radius:8px;'
    'font-weight:700;font-size:9.5pt}.foot{margin-top:16px;padding-top:8px;border-top:1px solid #e1d9f5;'
    'font-size:8.5pt;color:#5d5674}.foot p{margin:0 0 6px}'),
}'''

old_page_end = "'</style></head><body>@BODY@</body></html>')\n"
assert s.count(old_page_end) == 1
s = s.replace(old_page_end, old_page_end + THEME + "\n")

old_mp = '''        out += (f"--{boundary}\\r\\nContent-Disposition: form-data; name=\\"{name}\\"; filename=\\"{filename}\\"\\r\\n"
                f"Content-Type: application/octet-stream\\r\\n\\r\\n").encode() + data + b"\\r\\n"'''
new_mp = '''        if filename is None:   # 2026-12-07: a plain form value (Gotenberg options such as printBackground)
            out += f"--{boundary}\\r\\nContent-Disposition: form-data; name=\\"{name}\\"\\r\\n\\r\\n".encode() + data + b"\\r\\n"
            continue
        out += (f"--{boundary}\\r\\nContent-Disposition: form-data; name=\\"{name}\\"; filename=\\"{filename}\\"\\r\\n"
                f"Content-Type: application/octet-stream\\r\\n\\r\\n").encode() + data + b"\\r\\n"'''
assert s.count(old_mp) == 1, "multipart"
s = s.replace(old_mp, new_mp)

reps = [
    ('def md_to_pdf(markdown: str, title: str = "Document") -> dict:',
     'def md_to_pdf(markdown: str, title: str = "Document", theme: str = "") -> dict:'),
    ('    ![alt](gen:<id>) using an id from make_image. Returns {id, path, bytes, cached, removed}."""',
     '    ![alt](gen:<id>) using an id from make_image. theme: "" (plain) or "ticket" (colour page; style it with\n'
     '    ::: hero / ::: changed / ::: notes / ::: card / ::: log divs and [x]{.chip .p1} spans).\n'
     '    Returns {id, path, bytes, cached, removed}."""'),
    ('        jid = job_id("pdf", RENDER_VERSION, markdown, title)\n',
     '        if theme and theme not in THEMES:\n'
     '            raise StudioError("bad_theme", f"theme must be one of {sorted(THEMES)}")\n'
     '        jid = job_id("pdf", RENDER_VERSION, markdown, title, *([theme] if theme else []))\n'),
    ('            page = PAGE.replace("@TITLE@", title).replace("@BODY@", html)\n            fields = [("files", "index.html", page.encode())]\n',
     '            if theme:\n'
     '                page = (f\'<!doctype html><html><head><meta charset="utf-8"><title>{title}</title>\'\n'
     '                        f\'<style>{THEMES[theme]}</style></head><body>{html}</body></html>\')\n'
     '            else:\n'
     '                page = PAGE.replace("@TITLE@", title).replace("@BODY@", html)\n'
     '            fields = [("files", "index.html", page.encode())]\n'
     '            if theme:   # colour needs backgrounds printed; the @page size/margins come from the CSS\n'
     '                fields += [("printBackground", None, b"true"), ("preferCssPageSize", None, b"true")]\n'),
]
for a, b in reps:
    assert s.count(a) == 1, a[:60]
    s = s.replace(a, b)
p.write_text(s)
print("server.py patched: md_to_pdf theme='ticket'")
