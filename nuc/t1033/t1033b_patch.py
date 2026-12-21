#!/usr/bin/env python3
"""t1033b_patch.py (T1033 part B6, 2026-11-27 autopilot): the Abyss expiry sweep takes the item lock.

Usage: python3 t1033b_patch.py <abyss folder>   (patches app.py + test_abyss.py there; idempotent; refuses and
writes nothing when an anchor is missing)
Before: sweep() read each meta and dropped expired items WITHOUT _lock. open_once() renames the blob to
blob.open-<rand> and writes opened_at inside _lock, so a sweep running at the same moment could delete the claimed
file (drop_blobs removes every blob.*) or the folder under the meta write: the open answered 500 (FileNotFoundError
in _send_claimed or write_meta) instead of the file or a clean 410.
After: (1) sweep re-reads the meta inside _lock per item and decides there, so a claim and a drop are never
interleaved; (2) open_once re-checks expiry inside the lock (the sweep and the open agree on "expired");
(3) _send_claimed answers 410 when the claimed file is already gone, never a 500.
Tests added to test_abyss.py (a sweep blocked on _lock while an open wins; a gone claimed file -> 410).
OUTCOME: see the T1033 Review line in TODO-ALL.md for the sandbox run result.
"""
import sys
from pathlib import Path

root = Path(sys.argv[1])

STEPS = [
    ("app.py",
     '''        if done and now - done > 3600:
            drop_blobs(oid)                             # a claim whose stream never ran: its ciphertext goes too
        if done and now - done > KEEP_RECORD:
            drop_item(oid)
            out["records"] += 1
        elif not done and now > m.get("expires_at", 0):
            drop_item(oid)
            out["expired"] += 1
''',
     '''        # T1033 B6 (2026-11-27): decide and drop under _lock, on a meta re-read inside it. Before, this ran with
        # no lock, so an open claiming the item at the same moment lost its claimed file or folder (500).
        with _lock:
            m = read_meta(oid)
            if m is None:                               # gone since the read above (an open does not remove meta)
                continue
            done = m.get("opened_at") or m.get("burned_at")
            if done and now - done > 3600:
                drop_blobs(oid)                         # a claim whose stream never ran: its ciphertext goes too
            if done and now - done > KEEP_RECORD:
                drop_item(oid)
                out["records"] += 1
            elif not done and now > m.get("expires_at", 0):
                drop_item(oid)
                out["expired"] += 1
'''),
    ("app.py",
     '''            m = read_meta(oid) or m
            if m.get("opened_at") or m.get("burned_at"):
                return err(410, "gone", state="gone")
            wrong = bool(m.get("pin")) and not pin_match(m, got)
''',
     '''            m = read_meta(oid) or m
            # T1033 B6: expiry re-checked inside the lock too, so the open and the sweep agree on "expired".
            if m.get("opened_at") or m.get("burned_at") or time.time() > m.get("expires_at", 0):
                return err(410, "gone", state="gone")
            wrong = bool(m.get("pin")) and not pin_match(m, got)
'''),
    ("app.py",
     '''    the same answer (in the body: never a header, which a proxy could log)."""
    f = open(claimed, "rb")
''',
     '''    the same answer (in the body: never a header, which a proxy could log)."""
    try:
        f = open(claimed, "rb")
    except FileNotFoundError:                   # T1033 B6: already gone -> a clean 410, never a 500
        return err(410, "gone", state="gone")
'''),
    ("test_abyss.py",
     '''    check("expired item open -> 410", c.post("/api/items/%s/open" % oid4).status_code == 410)
''',
     '''    check("expired item open -> 410", c.post("/api/items/%s/open" % oid4).status_code == 410)

    # --- T1033 B6 (2026-11-27 autopilot): the sweep takes _lock per item and re-reads the meta inside it.
    # Same checks on the OLD app.py: the sweep does not wait and drops the item an open just claimed (FAIL).
    _, body5 = encrypt()
    oid5 = create(c, body5, expiry_hours=1).json()["id"]
    _now5 = time.time() + 2 * 3600                    # past oid5's 1 h expiry
    with abyss._lock:
        _t5 = threading.Thread(target=abyss.sweep, kwargs={"now": _now5})
        _t5.start()
        _t5.join(0.5)
        check("T1033 B6: the sweep waits for _lock before dropping an item",
              _t5.is_alive() and files_of(oid5) is not None)
        _m5 = json.load(open(os.path.join(DATA, oid5, "meta.json")))
        _m5["opened_at"] = int(_now5)                  # an open won the lock first (at the sweep's "now", so the
        # 1 h claimed-ciphertext cleanup does not apply yet)
        abyss.write_meta(oid5, _m5)
    _t5.join(10)
    check("T1033 B6: re-read inside the lock: the just-opened item and its blob are kept",
          not _t5.is_alive() and "blob" in (files_of(oid5) or []), str(files_of(oid5)))
    _r5 = abyss._send_claimed(os.path.join(DATA, oid5, "blob.open-gone"), {"view_code": "x", "opened_at": 1})
    check("T1033 B6: a claimed file already gone -> 410, not a 500", getattr(_r5, "status_code", 0) == 410)
'''),
]

texts = {n: (root / n).read_text(encoding="utf-8") for n in {s[0] for s in STEPS}}
bad = 0
for i, (name, old, new) in enumerate(STEPS, 1):
    t = texts[name]
    if new in t:
        print(f"step {i} {name}: already done")
    elif t.count(old) == 1:
        texts[name] = t.replace(old, new)
        print(f"step {i} {name}: ok")
    else:
        print(f"step {i} {name}: ANCHOR {'MISSING' if old not in t else 'NOT UNIQUE'}")
        bad += 1
if bad:
    print(f"refused: {bad} step(s) failed, nothing written")
    sys.exit(1)
for name, t in texts.items():
    (root / name).write_text(t, encoding="utf-8", newline="\n")
print("all ok")
