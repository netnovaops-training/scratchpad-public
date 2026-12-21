"""12-18: build_screen_index.py also writes the public relax/index.json (no video clips, no AI art). Run on NUC."""
import pathlib
P = pathlib.Path("/home/user/nuc-homelab/bin/build_screen_index.py"); t = P.read_text()
if "relax" not in t:
    a = 'tmp = ROOT / "index.json.tmp"; tmp.write_text(json.dumps(idx, separators=(",", ":"))); tmp.replace(ROOT / "index.json")\n'
    assert t.count(a) == 1
    t = t.replace(a, a + "# 12-18 public relax.example.com (no sign-in): Jason picked the living scenes, radio and sounds only\n"
      'pub = dict(idx, videos=[], art=[]); (ROOT / "relax").mkdir(exist_ok=True)\n'
      'tmp = ROOT / "relax" / "index.json.tmp"; tmp.write_text(json.dumps(pub, separators=(",", ":"))); tmp.replace(ROOT / "relax" / "index.json")\n')
    P.write_text(t)
print("ok")
