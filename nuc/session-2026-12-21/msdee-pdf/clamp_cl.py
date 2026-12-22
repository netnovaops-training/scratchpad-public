"""Review fix 12-21: a negative Content-Length made rfile.read(-1) wait for EOF and hang a thread. Clamp to >= 0.
Run in ~/print-dammit (app.py) and on the patch_* files. Idempotent."""
import re, sys
from pathlib import Path
pat = re.compile(r'(?<!max\(0, )min\(int\(self\.headers\.get\("Content-Length"\) or 0\), ([\d_]+)\)')
for f in sys.argv[1:]:
    p = Path(f); s = p.read_text(); n = len(pat.findall(s))
    p.write_text(pat.sub(r'max(0, min(int(self.headers.get("Content-Length") or 0), \1))', s)); print(f, n)
