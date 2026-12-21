"""Ask the local gemma4 (Ollama on this PC) whether each cut-out is a whole plant: crown, limbs and trunk present,
no stump or loose fragments (Jason 12-17: "some are missing some of the limbs and branches").
usage: grade.py FILE.webp...   prints PASS/FAIL per file. Nothing leaves the PC."""
import sys, io, json, base64, urllib.request
from PIL import Image
Q = ("This picture is a cut-out placed on a plain grey background. Is it ONE complete, natural-looking {what}: "
     "{parts} all present, with no missing chunks, no broken stump, no scattered loose fragments and no leftover "
     "background scenery? Reply with exactly PASS or FAIL, then a few words why.")
for f in sys.argv[1:]:
    im = Image.open(f).convert("RGBA"); bg = Image.new("RGBA", im.size, (150, 160, 170, 255)); bg.alpha_composite(im)
    bg = bg.convert("RGB"); bg.thumbnail((768, 768)); buf = io.BytesIO(); bg.save(buf, "JPEG", quality=85)
    tree = "tree-" in f
    q = Q.format(what="tree" if tree else "garden flower bed strip",
                 parts="a full leafy or flowering crown, branches and a trunk" if tree else "plants and flowers along the whole strip")
    body = json.dumps({"model": "gemma4:12b", "prompt": q, "images": [base64.b64encode(buf.getvalue()).decode()],
                       "stream": False, "options": {"temperature": 0}}).encode()
    r = json.load(urllib.request.urlopen(urllib.request.Request("http://localhost:11434/api/generate", body,
                                                                {"Content-Type": "application/json"}), timeout=300))
    ans = r.get("response", "").strip().replace("\n", " ")
    print(f"{'PASS' if ans.upper().startswith('PASS') else 'FAIL'}  {f}  {ans[:90]}", flush=True)
