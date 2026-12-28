"""CAM-12-21 step 2: front end. cam.js replaces snap.js; cam.css into find.css; opencv.js self-hosted (cached a year);
card "Make it" / Summary open the review sheet instead of making a page at once. Run on pat in ~/print-dammit."""
import shutil
from pathlib import Path
H = Path.home() / "print-dammit"; B = Path.home() / "archive-pd/2026-12-21"
for n in ("find.py", "static/index.html", "static/find.css"):
    shutil.copy2(H / n, B / (Path(n).name + ".before-cam2"))
def sub(t, o, n):
    assert t.count(o) == 1, (o[:70], t.count(o)); return t.replace(o, n)
p = H / "find.py"; s = p.read_text()
s = sub(s, 'if path in ("/find.js", "/find.css", "/snap.js"):', '''if path == "/opencv.js":   # CAM-12-21: 10 MB, same file every time -> the browser keeps it a year
        f = Path(__file__).parent / "static" / "opencv.js"
        h.send(200, f.read_bytes(), "text/javascript", cache="private, max-age=31536000, immutable")
        return True
    if path in ("/find.js", "/find.css", "/snap.js", "/cam.js"):''')
p.write_text(s)
p = H / "static/find.css"; s = p.read_text(); s += "\n" + (H / "cam.css").read_text(); p.write_text(s)
p = H / "static/index.html"; s = p.read_text()
s = sub(s, '<script src="/snap.js?v=1221r"></script>', '<script src="/cam.js?v=cam1221"></script>')
s = sub(s, "&#128247; Photo of a paper</button>", "&#128247; Scan with camera</button>")
s = sub(s, """    const r = await fetch('/api/nicer', {method:'POST', headers:{...H,'Content-Type':'application/json'},
      body: JSON.stringify({id, kind: card.querySelector('.kind').value, action, with: w.value})});""",
 """    if (action !== 'tailor' && window.pdReview) return window.pdReview.fromItem(id, action, card.querySelector('.kind').value);   // CAM-12-21: review first
    const r = await fetch('/api/nicer', {method:'POST', headers:{...H,'Content-Type':'application/json'},
      body: JSON.stringify({id, kind: card.querySelector('.kind').value, action, with: w.value})});""")
import re
s, n = re.subn(r'find\.css\?v=[\w-]+', 'find.css?v=cam1221', s)
print("find.css refs bumped:", n)
p.write_text(s); print("patched")
