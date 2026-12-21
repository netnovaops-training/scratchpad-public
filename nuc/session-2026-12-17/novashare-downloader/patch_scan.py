"""Patch download-scan: To Novashare/private/<video> -> intake hint=video shelf=private; other videos -> general."""
import pathlib
p = pathlib.Path("/home/user/nuc-homelab/download-scan/download_scan.py"); s = p.read_text()
R = [
('''    def __init__(self, path: pathlib.Path, boundary: str):
        name = path.name.replace('"', "_").replace("\\r", "").replace("\\n", "")
        self.parts = [
            f'--{boundary}\\r\\nContent-Disposition: form-data; name="file"; filename="{name}"\\r\\n'
''',
'''    def __init__(self, path: pathlib.Path, boundary: str, fields: dict | None = None):
        name = path.name.replace('"', "_").replace("\\r", "").replace("\\n", "")
        # 2026-12-17: plain form fields first (hint/shelf), so a MeTube video in To Novashare/private/ is filed private
        pre = "".join(f'--{boundary}\\r\\nContent-Disposition: form-data; name="{k}"\\r\\n\\r\\n{v}\\r\\n'
                      for k, v in (fields or {}).items())
        self.parts = [
            pre.encode() + f'--{boundary}\\r\\nContent-Disposition: form-data; name="file"; filename="{name}"\\r\\n'
'''),
('def send_to_novashare(p: pathlib.Path) -> tuple[bool, dict]:',
 'def send_to_novashare(p: pathlib.Path, fields: dict | None = None) -> tuple[bool, dict]:'),
('    body = _Body(p, boundary)', '    body = _Body(p, boundary, fields)'),
('''    base = ROOT / SEND_DIR
    ok, ans = send_to_novashare(p)''',
'''    base = ROOT / SEND_DIR
    # 2026-12-17 (Jason): MeTube saves adult or "private" links under To Novashare/private/ -> private video shelf;
    # any other video -> general video shelf; everything else is sorted by Novashare as before.
    fields = None
    if len(rel.parts) >= 3 and rel.parts[1] == "private":
        fields = {"hint": "video", "shelf": "private"}
    elif p.suffix.lower() in VIDEO_EXT:
        fields = {"hint": "video", "shelf": "general"}
    ok, ans = send_to_novashare(p, fields)'''),
]
for a, b in R:
    assert s.count(a) == 1, a[:60]
    s = s.replace(a, b)
p.write_text(s)
print("patched")
