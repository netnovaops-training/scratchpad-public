"""selfhost_fonts.py (12-09 lean C2): Google Fonts CSS (/tmp/gf.css) -> fonts/*.woff2 + @font-face block on top of app.css.
Keeps latin + latin-ext only (the page is English); run in tickets-app/lean/."""
import re, subprocess
css = open("/tmp/gf.css").read()
blocks = re.findall(r"/\* ([a-z-]+) \*/\s*(@font-face \{.*?\})", css, re.S)
out = ["/* lean 12-09: Google fonts self-hosted (latin + latin-ext only); WAS a render-blocking third-party stylesheet */"]
for sub, b in blocks:
    if sub not in ("latin", "latin-ext"):
        continue
    url = re.search(r"url\((https://[^)]+)\)", b).group(1)
    fam = re.search(r"font-family: '([^']+)'", b).group(1).lower().replace(" ", "-")
    sty = re.search(r"font-style: (\w+)", b).group(1)
    name = f"{fam}-{sty}-{sub}.woff2"
    subprocess.run(["curl", "-s", "-o", f"fonts/{name}", url], check=True)
    out.append(b.replace(url, f"fonts/{name}"))
app = open("app.css").read()
open("app.css", "w").write("\n".join(out) + "\n" + app)
print(len(out) - 1, "faces")
