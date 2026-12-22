"""patch_askideas2.py: tidy example-question titles (last folder part, no dates/prefixes/upload ids, skip scans)."""
import pathlib
p = pathlib.Path("bridge.py")
s = p.read_text()
a = '''        t = re.sub(r"^VA claim: |\\.(pdf|jpe?g|png|txt)$", "", r["title"] or "", flags=re.I).strip()'''
b = '''        t = (r["title"] or "").split("/")[-1]                       # last part of a folder path
        t = re.sub(r"^(VA claim|Mom|Jason|Zanetta): |\\.(pdf|jpe?g|png|txt|md)$", "", t, flags=re.I)
        t = re.sub(r"^\\d{4}-\\d{2}-\\d{2}\\s*|-[0-9a-f]{6}$", "", t).strip()   # leading date, upload id
        if t.lower().startswith("scan "):
            continue'''
assert s.count(a) == 1
p.write_text(s.replace(a, b))
print("ok")
