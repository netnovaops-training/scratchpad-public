"""laptop_lane.py (2026-12-23, Jason: "transfer 100 megabytes series ... transfer back the completed files and erase
the files that were transferred so that there's a steady stream ... if it works better ... send a larger amount").

Runs as a thread inside webp_convert.py --laptop. The laptop (100.64.0.19, ssh port 22) cannot see the NAS share,
so the PC carries the files:
  1. take ~batch_mb of photos from the shared queue, copy them from the NAS to %TEMP%\\webp-lane\\bNNNNN,
     scp the folder to the laptop C:\\convert\\bNNNNN, start laptop_encode.py there (WORKERS processes);
  2. while the laptop encodes series N, the PC prepares and sends series N+1 (streaming);
  3. series N done: scp its out\\ folder back, then commit() each WebP on the PC exactly like a PC-made one
     (write next to the JPG, face regions, read back, original -> holding). A JPG changed since it was sent is
     left alone; then the laptop folder and the local folder are erased.
  Ramp: if the laptop was already idle when the PC came to collect, the next series doubles (max MAX_MB).
  12-23 test: the laptop was away from home (Tailscale over the internet, 166 ms): scp of 132 files one by one
  took minutes, so each series now travels as ONE tar file each way (Windows tar.exe on both ends).
A failed series records NOTHING, so those photos are simply taken again next run. The NUC is never used (Jason).
"""
import json, os, re, shutil, subprocess, tempfile, time
from concurrent.futures import ThreadPoolExecutor

import webp_convert as wc

HOST = "100.64.0.19"
RDIR = "C:/convert"
WORKERS = 12          # laptop Ryzen 7 7730U: 16 threads, 38 GB RAM (~0.4 GB per process)
SAVE_THREADS = 4
MAX_MB = 400        # away from home the upload is the limit (~1 MB/s seen 12-23), bigger buys nothing
LOCAL = os.path.join(tempfile.gettempdir(), "webp-lane")
TAR = r"C:\Windows\System32\tar.exe"
SSH = ["ssh", "-o", "ConnectTimeout=15", "-o", "BatchMode=yes", "-o", "LogLevel=ERROR", "-p", "22", HOST]


def _scp(src, dst, timeout=1800):
    return subprocess.run(["scp", "-q", "-r", "-o", "BatchMode=yes", "-o", "LogLevel=ERROR", "-P", "22", src, dst],
                          capture_output=True, text=True, timeout=timeout, stdin=subprocess.DEVNULL)


def _say(msg):
    print(f"LAPTOP {time.strftime('%T')} {msg}", flush=True)


def send(n, items):
    d = os.path.join(LOCAL, f"b{n:05}")
    os.makedirs(d, exist_ok=True)
    meta = []
    for i, (p, rel, tags, people) in enumerate(items):
        try:
            tags = wc.full_tags(p, tags, people)
            st = os.stat(p)
            name = f"{i:05}{os.path.splitext(p)[1].lower()}"
            shutil.copyfile(p, os.path.join(d, name))
            meta.append(dict(name=name, rel=rel, p=p, tags=tags, people=people, expect=[st.st_size, int(st.st_mtime)]))
        except OSError as e:   # file vanished / locked: skip it, it is taken again next run
            _say(f"skip {rel}: {type(e).__name__}")
    json.dump([dict(name=m["name"], tags=m["tags"]) for m in meta], open(os.path.join(d, "batch.json"), "w"))
    mb = sum(m["expect"][0] for m in meta) / 1e6
    name = f"b{n:05}"
    tarf = os.path.join(LOCAL, name + ".tar")
    subprocess.run([TAR, "-cf", tarf, "-C", LOCAL, name], check=True, capture_output=True, timeout=600)
    r = _scp(tarf, f"{HOST}:{RDIR}/")
    os.remove(tarf)
    if r.returncode:
        raise RuntimeError(f"send {name}: {r.stderr.strip()[:200]}")
    remote = (f'tar -xf C:/convert/{name}.tar -C C:/convert && del "C:\\convert\\{name}.tar" && '
              f"py -3 -P {RDIR}/laptop_encode.py {RDIR}/{name} {WORKERS} && "
              f"tar -cf C:/convert/{name}-out.tar -C C:/convert/{name} out")
    proc = subprocess.Popen(SSH + [remote], stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                            stdin=subprocess.DEVNULL, text=True)
    _say(f"sent b{n:05}: {len(meta)} photos, {mb:.0f} MB")
    return dict(n=n, d=d, meta=meta, proc=proc, t=time.time())


def collect(b, record):
    """Returns True when the laptop had already finished (it waited for us: send more next time)."""
    idle = b["proc"].poll() is not None
    name = f"b{b['n']:05}"
    try:
        try:
            out, _ = b["proc"].communicate(timeout=3600)
        except subprocess.TimeoutExpired:
            b["proc"].kill()
            raise RuntimeError(f"encode {name}: laptop took over 1 h")
        if b["proc"].returncode:
            raise RuntimeError(f"encode {name} exit {b['proc'].returncode}: {out.strip()[-300:]}")
        tarf = os.path.join(LOCAL, name + "-out.tar")
        r = _scp(f"{HOST}:{RDIR}/{name}-out.tar", tarf)
        if r.returncode:
            raise RuntimeError(f"fetch {name}: {r.stderr.strip()[:200]}")
        subprocess.run([TAR, "-xf", tarf, "-C", b["d"]], check=True, capture_output=True, timeout=600)
        os.remove(tarf)
        res = json.load(open(os.path.join(b["d"], "out", "results.json")))
        def save(m):
            x = res.get(m["name"]) or dict(row={}, problems=["laptop: no result"], size=[0, 0])
            try:
                if x["problems"]:
                    record(m["rel"], dict(x["row"], status="kept-jpg", note="; ".join(x["problems"])), "lap")
                    return
                data = open(os.path.join(b["d"], "out", m["name"] + ".webp"), "rb").read()
                # never trust results.json: checks re-run here on the PC's own copy of the original
                row, size, problems = wc.verify_webp(os.path.join(b["d"], m["name"]), data)
                row["tags"] = " ".join(m["tags"])
                if problems:
                    record(m["rel"], dict(row, status="kept-jpg", note="pc check: " + "; ".join(problems)), "lap")
                    return
                record(m["rel"], wc.commit(m["p"], m["rel"], data, row, size, m["people"],
                                           expect=tuple(m["expect"])), "lap")
            except Exception as e:   # one bad file never stops the series
                record(m["rel"], dict(status="error", note=f"lap {type(e).__name__}"), "lap")

        # 12-23: 126 saves one by one took ~20 of a series' 26 minutes (NAS round trips): 4 at a time.
        # Each photo is its own file, record() holds the manifest lock, so this is safe.
        with ThreadPoolExecutor(SAVE_THREADS) as tp:
            list(tp.map(save, b["meta"]))
        _say(f"done {name} in {time.time() - b['t']:.0f} s{' (laptop was idle)' if idle else ''}")
    except Exception as e:
        _say(f"FAILED {e} (nothing recorded: taken again next run)")
        idle = False   # a failed series never ramps the size up
    finally:
        erase(name)
    return idle


def erase(name):
    """Erase both copies of one series: laptop folder + tars, local folder + tars (literal per-series names)."""
    r = subprocess.run(SSH + [f'rmdir /s /q "C:\\convert\\{name}" 2>nul & del /q "C:\\convert\\{name}.tar" '
                              f'"C:\\convert\\{name}-out.tar" 2>nul & if exist "C:\\convert\\{name}" exit 1'],
                       capture_output=True, timeout=300, stdin=subprocess.DEVNULL)
    if r.returncode:
        _say(f"WARNING laptop copy of {name} not erased (cleared at next start)")
    shutil.rmtree(os.path.join(LOCAL, name), ignore_errors=True)
    for t in (name + ".tar", name + "-out.tar"):
        try:
            os.remove(os.path.join(LOCAL, t))
        except OSError:
            pass


def purge_leftovers():
    """At lane start: series left by a crash or kill are erased on both machines (b00001.. pattern only)."""
    subprocess.run(SSH + ['for /d %d in (C:\\convert\\b?????) do rmdir /s /q "%d" & del /q C:\\convert\\b?????*.tar 2>nul'],
                   capture_output=True, timeout=300, stdin=subprocess.DEVNULL)
    if os.path.isdir(LOCAL):
        for e in os.listdir(LOCAL):
            if re.fullmatch(r"b\d{5}(-out)?(\.tar)?", e):
                path = os.path.join(LOCAL, e)
                shutil.rmtree(path, ignore_errors=True) if os.path.isdir(path) else os.remove(path)


def run(take, record, batch_mb=100):
    """Stream series until the queue is empty. Every series that was sent is collected (or erased) exactly once."""
    target, n, prev = batch_mb, 0, None
    purge_leftovers()
    while True:
        cur, stop = None, False
        try:
            items = take.take_bytes(target * 1_000_000)
        except Exception as e:
            _say(f"lane stopped: {e}")
            items, stop = [], True
        if items:
            n += 1
            try:
                cur = send(n, items)
            except Exception as e:   # nothing recorded for this series: taken again next run
                _say(f"FAILED send b{n:05}: {e}; lane stops")
                erase(f"b{n:05}")
                stop = True
        if prev and collect(prev, record) and target < MAX_MB:
            target = min(MAX_MB, target * 2)
            _say(f"ramp: next series {target} MB")
        prev = cur
        if not prev and (stop or not items):
            break
