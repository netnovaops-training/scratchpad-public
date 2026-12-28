"""laptop_encode.py (2026-12-23): runs ON THE LAPTOP in C:\\convert. Encodes one series folder made by
laptop_lane.py: every photo -> verified WebP in <series>\\out\\, results in out\\results.json. Never touches the NAS.
Usage: py -3 -P laptop_encode.py (-P, not -I: -I hides the user site where Pillow/numpy live) C:/convert/b00001 12"""
import json, os, sys
from concurrent.futures import ProcessPoolExecutor

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import webp_convert as wc  # noqa: E402  (copied next to this file)


def one(job):
    d, name, tags = job
    try:
        data, row, problems, size = wc.encode(os.path.join(d, name), tags)
        if not problems:
            with open(os.path.join(d, "out", name + ".webp"), "wb") as f:
                f.write(data)
        return name, dict(row=row, problems=problems, size=list(size))
    except Exception as e:
        return name, dict(row={}, problems=[f"laptop {type(e).__name__}"], size=[0, 0])


if __name__ == "__main__":
    d = sys.argv[1]
    os.makedirs(os.path.join(d, "out"), exist_ok=True)
    meta = json.load(open(os.path.join(d, "batch.json")))
    with ProcessPoolExecutor(int(sys.argv[2]) if len(sys.argv) > 2 else 12) as ex:
        res = dict(ex.map(one, [(d, m["name"], m["tags"]) for m in meta], chunksize=2))
    json.dump(res, open(os.path.join(d, "out", "results.json"), "w"))
    print(sum(1 for v in res.values() if not v["problems"]), "of", len(res), "ok")
