"""GUARD-12-21 stopgap: a JPEG sent raw to lp printed 100s of garbage pages (job 6, 17:47). Only %PDF- files reach lp.
Covers /api/print (incl. saver copy). camread save always sends a Gotenberg PDF. Run on pat in ~/print-dammit."""
from pathlib import Path
p = Path.home() / "print-dammit/app.py"; s = p.read_text()
old = '''            cmd = ["lp", "-h", "localhost", "-d", PRN, "-n", str(copies), "-t", it["name"]]
            if lp_rng:'''
new = '''            try:   # GUARD-12-21: a JPEG sent raw printed 100s of pages of garbage. Only real PDFs reach the printer.
                with open(f, "rb") as fh:
                    head = fh.read(5)
            except OSError:
                head = b""
            if head != b"%PDF-":
                return self.send(409, {"error": "Photos can't print straight yet. Use Make it nicer or Scan with camera."})
            cmd = ["lp", "-h", "localhost", "-d", PRN, "-n", str(copies), "-t", it["name"]]
            if lp_rng:'''
assert s.count(old) == 1
p.write_text(s.replace(old, new)); print("guard in")
