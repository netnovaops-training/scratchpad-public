#!/usr/bin/env python3
"""patch_dl.py (12-22): My jobs says "Download both". Run in ~/print-dammit; safe to run twice."""
import re
from pathlib import Path
p = Path("static/jobs.js"); s = p.read_text(encoding="utf-8"); s, n = re.subn(r"Save both to this \$\{[^}]*\}</button>", "Download both</button>", s); p.write_text(s, encoding="utf-8")
q = Path("static/index.html"); q.write_text(q.read_text(encoding="utf-8").replace("/jobs.js?v=co1222", "/jobs.js?v=dl1222"), encoding="utf-8"); print("changed", n, "now", s.count("Download both</button>"))
