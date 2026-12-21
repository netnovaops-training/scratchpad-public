"""12-19 ivy pond: mirror line for the live pond mirror (matches the photo's own far-tree reflection, tuned by
sweep_mirror_y.py). Other water scenes set their own "mirror_y"; default is water_top. Usage: set_mirror_y.py <manifest>"""
import json, sys
p = sys.argv[1]; raw = open(p, encoding="utf-8").read(); m = json.loads(raw)
for s in m["scenes"]:
    if s.get("id") == "ivy-pond": s["mirror_y"] = 0.21
out = json.dumps(m, indent=1, ensure_ascii=False) + ("\n" if raw.endswith("\n") else "")
f = open(p, "r+", encoding="utf-8"); f.write(out); f.truncate(); f.close(); print("ok")
