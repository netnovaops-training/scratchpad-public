"""Draw a list of pictures through the imagine service (RealVisXL), from inside the kitchen container.
Input: jobs.json [{"out": "sky/clear-morning.webp", "prompt": ..., "negative": ..., "width":, "height":, "out_max":, "seed":}]
Writes under /tmp/garden-art/<out>; skips files that exist (safe to re-run). Prints one line per picture.
"""
import json, sys, time, pathlib, httpx
BASE = pathlib.Path("/tmp/garden-art")
jobs = json.load(open(sys.argv[1]))
with httpx.Client(timeout=600) as c:
    for i, j in enumerate(jobs, 1):
        out = BASE / j["out"]
        if out.exists():
            continue
        out.parent.mkdir(parents=True, exist_ok=True)
        t = time.time()
        try:
            r = c.post("http://imagine:8020/draw", json={k: j[k] for k in ("prompt", "negative", "width", "height", "out_max", "seed") if k in j} | {"fmt": "webp"})
        except httpx.HTTPError as e:  # 12-17: GPU busy with other work -> ReadTimeout killed the whole batch; now skip, re-run fills gaps
            print(f"{i}/{len(jobs)} FAIL {j['out']} {type(e).__name__}", flush=True)
            time.sleep(60)
            continue
        if r.status_code != 200 or not r.content[:4] == b"RIFF":
            print(f"{i}/{len(jobs)} FAIL {j['out']} {r.status_code} {r.text[:120]}", flush=True)
            time.sleep(20)
            continue
        out.write_bytes(r.content)
        print(f"{i}/{len(jobs)} {j['out']} {len(r.content)//1024}KB {time.time()-t:.0f}s", flush=True)
