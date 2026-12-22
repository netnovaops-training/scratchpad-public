"""CAM-12-21 step 1: backend for camera scan + review (camread.py), tesseract in the image. Run on pat."""
import shutil
from pathlib import Path
H = Path.home() / "print-dammit"; B = Path.home() / "archive-pd/2026-12-21"; B.mkdir(parents=True, exist_ok=True)
for n in ("Dockerfile", "app.py"):
    shutil.copy2(H / n, B / (n + ".before-cam1"))
def sub(t, o, n):
    assert t.count(o) == 1, (o[:60], t.count(o)); return t.replace(o, n)
p = H / "Dockerfile"; s = p.read_text()
s = sub(s, "poppler-utils \\\n", "poppler-utils tesseract-ocr tesseract-ocr-eng \\\n")
s = sub(s, "howto.py saver.py /app/", "howto.py saver.py camread.py /app/")
p.write_text(s)
p = H / "app.py"; s = p.read_text()
s = sub(s, "import saver   # noqa: E402", "import camread   # noqa: E402  camera scan + review before print (12-21)\nimport saver   # noqa: E402")
s = sub(s, "        if printer_admin.get(self, path, self.who()):", "        if camread.get(self, path, self.who() if path.startswith(\"/api/cam/\") else None):   # CAM-12-21\n            return\n        if printer_admin.get(self, path, self.who()):")
s = sub(s, """        email = self.who()
        if not email:
            return
        if urlparse(self.path).path != "/api/upload" or not self.writable():""", """        email = self.who()
        if not email:
            return
        if camread.put(self, urlparse(self.path).path, email):   # CAM-12-21: /api/cam/page
            return
        if urlparse(self.path).path != "/api/upload" or not self.writable():""")
s = sub(s, """        if path == "/api/saver" and self.writable():   # SAVER-12-21""", """        if camread.post(self, path, email):   # CAM-12-21: /api/cam/read|preview|save, /api/read
            return
        if path == "/api/saver" and self.writable():   # SAVER-12-21""")
p.write_text(s); print("patched")
