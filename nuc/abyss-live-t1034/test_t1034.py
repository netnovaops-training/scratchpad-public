#!/usr/bin/env python3
"""test_t1034.py - T1034: a share ended by the sweep THREAD ends its stream alias at once (2026-11-27).

    docker run --rm -v $PWD/test_t1034.py:/app/test_t1034.py <test image> python test_t1034.py

Before the fix _end_aliases called asyncio.get_running_loop() in the sweep thread, hit RuntimeError and left the
member stream running to the 600 s reaper cap. Checks: (1) from a thread with a saved loop, rb_end_item(alias,
"album-end") runs on the loop thread within 2 s and the alias is gone; (2) on the loop itself it still runs;
(3) from a thread with no saved loop it does not raise. Talks to nothing live; fake rb_end_item records calls.
"""
import asyncio
import os
import sys
import tempfile
import threading

DATA = tempfile.mkdtemp(prefix="abyss-t1034-")
os.environ.update({"ABYSS_DATA": DATA, "ABYSS_ADMIN_EMAILS": "jason@example.test",
                   "ABYSS_ALLOWED_PEERS": "testclient", "ABYSS_PUBLIC_URL": "https://abyss.example.test",
                   "ABYSS_SWEEP_SECONDS": "3600", "ABYSS_PROXY_SECRET": "proxy-test-" + "p" * 24,
                   "ABYSS_RB_SECRET": "rb-test-" + "r" * 32, "ABYSS_RB_NET": "10.251.31.0/24",
                   "ABYSS_FIND_AUTO": "0"})
os.environ.pop("ABYSS_FIND", None)

import app as core                       # noqa: E402  (env first)
import album                             # noqa: E402

ok_all = True
calls = []                               # (alias, why, thread name)


def check(name, cond, extra=""):
    global ok_all
    ok_all &= bool(cond)
    print(("PASS " if cond else "FAIL ") + name + (("  [" + extra + "]") if extra else ""), flush=True)


async def fake_end(oid, why):
    calls.append((oid, why, threading.current_thread().name))


core.rb_end_item = fake_end


def alias(k, aid="A1", gid="G1"):
    album._aliases[k] = {"aid": aid, "gid": gid, "sid": "s", "rb_hash": "h", "k2": "k", "view_code": "c",
                         "expires": 0, "used": False}


async def main():
    threading.current_thread().name = "loop"
    # (3) no saved loop, called from a thread: must not raise, must not call
    album._LOOP = None
    alias("noloop")
    err = []
    t = threading.Thread(target=lambda: _safe(lambda: album._end_aliases("A1", "G1"), err), name="sweep")
    t.start()
    t.join()
    await asyncio.sleep(0.2)
    check("thread, no saved loop: no error, no end call", not err and not calls, repr(err))
    check("thread, no saved loop: alias still popped", "noloop" not in album._aliases)

    # (1) saved loop, called from the sweep thread (the real case)
    album._LOOP = asyncio.get_running_loop()
    alias("viaThread")
    alias("otherGrant", gid="G2")
    t = threading.Thread(target=lambda: _safe(lambda: album._end_aliases("A1", "G1"), err), name="sweep")
    t.start()
    t.join()
    for _ in range(20):
        if calls:
            break
        await asyncio.sleep(0.1)
    check("thread: rb_end_item(alias, 'album-end') ran", calls[:1] and calls[0][:2] == ("viaThread", "album-end"),
          repr(calls))
    check("thread: it ran on the loop thread, not the sweep thread", calls[:1] and calls[0][2] == "loop")
    check("thread: alias gone, other grant's alias kept",
          "viaThread" not in album._aliases and "otherGrant" in album._aliases)
    check("thread: task not left in _rb_bg", not core._rb_bg, repr(core._rb_bg))

    # (2) on the loop (an album route ending a grant) still works
    calls.clear()
    album._end_aliases("A1", None)
    await asyncio.sleep(0.2)
    check("loop: whole-album end ran for the other grant", calls[:1] and calls[0][:2] == ("otherGrant", "album-end"),
          repr(calls))
    check("no thread errors", not err, repr(err))


def _safe(fn, err):
    try:
        fn()
    except Exception as e:               # noqa: BLE001 - the test reports any error
        err.append(repr(e))


asyncio.run(main())
print("ALL PASS" if ok_all else "SOME FAILED", flush=True)
sys.exit(0 if ok_all else 1)
