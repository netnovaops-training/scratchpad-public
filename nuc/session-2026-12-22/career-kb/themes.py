"""themes.py (12-22, P1-UI-resume-themes): resume styles. Same .md, same reading order for applicant systems; only the look changes.
classic = Times New Roman (packs.py). The others are denser: smaller type, more proven lines. Colours are dark enough for text and stay readable in grey."""
import re
# name -> (what it is called on the page, default colour, one plain line for the picker)
THEMES = {"classic": ("Classic", "navy", "Times New Roman. Safe everywhere."),
          "margin": ("Side labels", "teal", "Section names sit in the left margin, so the eye finds a part fast."),
          "band": ("Color band", "navy", "Your name on a solid band across the top."),
          "path": ("Career path", "forest", "Jobs hang on one line from newest to oldest."),
          "columns": ("Dates on the left", "slate", "Dates in their own column, so your eye runs straight down them."),
          "dense": ("Black and white", "black", "Strong black on white, with the most facts on one page.")}
COLORS = {"black": "#000000", "navy": "#16324f", "teal": "#0b5458", "forest": "#2a5a3b", "brick": "#7b2d26", "slate": "#36424d"}
BASE = """*{box-sizing:border-box}body{margin:0;color:#000;font-family:FACE;font-size:SIZE;line-height:1.27;-webkit-print-color-adjust:exact}
h1,h2,h3,p,ul{margin:0;padding:0}h1,h2{color:INK}h2,h3{break-after:avoid}hr{display:none}
h3{font-size:1em;display:flex;justify-content:space-between;gap:12px;margin-top:6px}h3 .d{font-variant-numeric:tabular-nums}h3 .o{font-weight:400}h3 .d{font-weight:400;white-space:nowrap}
h3 span:first-child{flex:1 1 auto;min-width:0}h3 .d{flex:0 0 1.38in;text-align:right}.work li,.work p.n,.projects li{margin-right:1.55in}section>div>h3:first-child{margin-top:0}ul{padding-left:17px}li{margin:1.4px 0}li,p{text-wrap:pretty}a{color:inherit;text-decoration:none}li::marker{color:INK}p.n{font-style:italic}.foot{display:none}"""
CSS = {
 "margin": """@page{size:Letter;margin:.5in .6in}h1{font-size:25pt;line-height:1;font-weight:700}h1+p{font-size:12pt;font-weight:700;margin-top:3px}h1+p+p{margin-top:2px}
header{padding-bottom:7px}header p+p{white-space:nowrap}section{display:grid;grid-template-columns:1.04in 1fr;column-gap:.14in;padding-top:6px;margin-top:6px;border-top:1px solid #b9c4c6}h2{font-size:1.04em;font-weight:700;line-height:1.2}""",
 "band": """@page{size:Letter;margin:0}body{padding:0 .62in .4in}header{background:INK;margin:0 -.62in 9px;padding:.36in .62in .2in;color:#fff}h1{color:#fff;font-size:27pt;line-height:1;font-weight:700}
header p{color:#fff}h1+p{font-size:12.5pt;margin-top:4px}h1+p+p{margin-top:3px}h2{font-size:1.16em;margin:8px 0 2px}""",
 "path": """@page{size:Letter;margin:.5in .65in}h1{font-family:Caladea,serif;font-size:28pt;line-height:1}h1+p{font-size:12pt;font-weight:700;margin-top:3px}h1+p+p{margin-top:2px;padding-bottom:3px}
h2{font-family:Caladea,serif;font-size:1.26em;margin:8px 0 2px}.work{border-left:2px solid INK;margin-left:4px;padding-left:13px}.work h3{position:relative}.work h3::before{content:"";position:absolute;left:-18.5px;top:.32em;width:9px;height:9px;border-radius:50%;background:INK}""",
 "columns": """@page{size:Letter;margin:.5in .6in}h1{font-size:25pt;line-height:1;font-weight:700}h1+p{font-size:12pt;font-weight:700;margin-top:3px}h1+p+p{margin-top:2px;padding-bottom:4px}
h2{font-size:1.08em;margin:9px 0 5px;padding:2.5px 8px;background:#eceff1}.work h3,.projects h3{display:grid;grid-template-columns:1.3in minmax(0,1fr);column-gap:.18in;margin-top:7px}.work h3 span:first-child,.projects h3 span:first-child{grid-column:2;grid-row:1}.work h3 .d,.projects h3 .d{grid-column:1;grid-row:1;text-align:left;color:INK;font-weight:700}
.work ul,.projects ul{margin-left:1.48in}.work p.n{margin-left:1.48in}.work li,.work p.n,.projects li{margin-right:0}""",
 "dense": """@page{size:Letter;margin:0}body{padding:0 .5in .36in}header{background:INK;margin:0 -.5in 7px;padding:.27in .5in .15in}header h1,header p{color:#fff}h1{font-size:24pt;line-height:1;font-weight:700}h1+p{font-size:11.5pt;font-weight:700;margin-top:3px}h1+p+p{margin-top:2px;font-size:10pt}
h2{font-size:1.14em;margin:8px 0 2px;border-bottom:1.5px solid INK}.skills ul,.education ul{columns:2;column-gap:.25in}.skills li,.education li{break-inside:avoid}""",
}
FACE = {"columns": "Carlito,Calibri,sans-serif", "margin": "Carlito,Calibri,sans-serif", "band": "'Liberation Sans',Arial,sans-serif", "path": "Carlito,Calibri,sans-serif", "dense": "'Noto Sans Display','Noto Sans',sans-serif"}
SIZES = {"columns": ("11.6pt", "11.2pt", "10.8pt", "10.4pt"), "margin": ("11.6pt", "11.2pt", "10.8pt", "10.4pt"), "band": ("10.6pt", "10.2pt", "9.8pt"), "path": ("11.6pt", "11.2pt", "10.8pt", "10.4pt"), "dense": ("10.6pt", "10.2pt", "9.8pt")}
def html(body, theme, size, color=None):
    """body = the inside of <body> from packs.to_html. Wraps header and sections; adds, removes and reorders nothing."""
    ink = COLORS[color if color in COLORS else THEMES[theme][1]]; parts = re.split(r"(?=<h2>)", body); out = [f"<header>{parts[0]}</header>"]
    for p in parts[1:]:
        m = re.match(r"<h2>(.*?)</h2>(.*)", p, re.S); k = "work" if "Experience" in m[1] else m[1].split()[0].lower(); out.append(f"<section><h2>{m[1]}</h2><div class='{k}'>{m[2]}</div></section>")
    css = (BASE + CSS[theme]).replace("INK", ink).replace("FACE", FACE[theme]).replace("SIZE", size)
    return f"<!doctype html><html lang=en><meta charset=utf-8><title>Resume</title><style>{css}</style><body>{''.join(out)}</body></html>"
