#!/usr/bin/env python3
"""get_fonts.py - self-host the city page fonts (Bungee, Alfa Slab One, Atkinson Hyperlegible; SIL OFL) so visitors'
browsers never call Google (T1094, 2026-11-28). Latin subset only. Writes <dir>/*.woff2 + <dir>/fonts.css.

    python3 get_fonts.py ~/nuc-homelab/web/public/tour/vegas/fonts
"""
import re
import sys
import urllib.request
from pathlib import Path

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
URL = ("https://fonts.googleapis.com/css2?family=Bungee&family=Alfa+Slab+One"
       "&family=Atkinson+Hyperlegible:ital,wght@0,400;0,700;1,400&display=swap")

out_dir = Path(sys.argv[1]).expanduser()
out_dir.mkdir(parents=True, exist_ok=True)
css = urllib.request.urlopen(urllib.request.Request(URL, headers={"User-Agent": UA}), timeout=30).read().decode()
faces = []
for sub, body in re.findall(r"/\* ([\w-]+) \*/\s*@font-face \{(.*?)\}", css, re.S):
    if sub != "latin":
        continue
    fam = re.search(r"font-family: '([^']+)'", body).group(1)
    style = re.search(r"font-style: (\w+)", body).group(1)
    weight = re.search(r"font-weight: (\d+)", body).group(1)
    url = re.search(r"url\((https://[^)]+\.woff2)\)", body).group(1)
    rng = re.search(r"unicode-range: ([^;]+);", body).group(1)
    name = f"{fam.replace(' ', '')}-{weight}{'i' if style == 'italic' else ''}.woff2"
    (out_dir / name).write_bytes(urllib.request.urlopen(url, timeout=30).read())
    faces.append(f'@font-face{{font-family:"{fam}";font-style:{style};font-weight:{weight};font-display:swap;'
                 f'src:url({name}) format("woff2");unicode-range:{rng}}}')
(out_dir / "fonts.css").write_text("\n".join(faces) + "\n")
print(len(faces), "faces in", out_dir)
