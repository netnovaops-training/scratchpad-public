#!/usr/bin/env python3
"""test_reserve.py (2026-12-06 autopilot, P2-API-novashare-reserve-disk-space-across-concurrent). SANDBOX only.

    python3 test_reserve.py SERIAL_BASE MULTIPART_BASE        (env INTAKE_KEY = the sandbox key)

Both sandboxes run with INTAKE_RESERVE_MB set so that only ~400 MB of the disk looks free (test_reserve.sh does
that), so no real disk is filled. Checks:
 1 serial: two /up/start of 250 MB (no parallel). First 200 OK; second must be 507 (old code: 200, nothing held).
 2 multipart: POST /upload declaring 250 MB, send 1 KB and hold the socket open; a second identical POST must be
   answered 507 at once (old code: let in, it just waits for its body). Then close the first, and a third post
   must be let in again (the hold is released in finally).
"""
import json
import os
import socket
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

SER, MUL = sys.argv[1], sys.argv[2]
KEY = os.environ["INTAKE_KEY"]
HDR = {"X-Drop-Key": KEY, "X-Auth-Level": "full", "X-Auth-Email": "user1@example.com"}
MB = 1048576
ok_all = True


def check(name, cond, detail=""):
    global ok_all
    ok_all &= bool(cond)
    print(("PASS " if cond else "FAIL ") + name + (f"  ({detail})" if detail else ""))


def start(size):
    rq = urllib.request.Request(SER + "/up/start", method="POST",
                                data=json.dumps({"name": "big.bin", "size": size}).encode(),
                                headers={**HDR, "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(rq, timeout=30) as r:
            return r.status
    except urllib.error.HTTPError as e:
        return e.code


def open_post(declared):
    """Send headers + 1 KB of a multipart /upload declaring `declared` bytes; return (socket, status or None)."""
    u = urllib.parse.urlsplit(MUL)
    s = socket.create_connection((u.hostname, u.port), timeout=5)
    head = (f"POST /upload HTTP/1.1\r\nHost: {u.hostname}\r\nContent-Length: {declared}\r\n"
            "Content-Type: multipart/form-data; boundary=xxBOUNDxx\r\n"
            + "".join(f"{k}: {v}\r\n" for k, v in HDR.items()) + "\r\n")
    body = (b"--xxBOUNDxx\r\nContent-Disposition: form-data; name=\"file\"; filename=\"big.bin\"\r\n"
            b"Content-Type: application/octet-stream\r\n\r\n") + b"\0" * 1024
    s.sendall(head.encode() + body)
    s.settimeout(3)
    try:
        first = s.recv(200).decode(errors="replace")
        return s, int(first.split()[1]) if first.startswith("HTTP/") else None
    except socket.timeout:
        return s, None          # no answer yet = let in, server waits for the rest of the body


st1, st2 = start(250 * MB), start(250 * MB)
check("serial first start allowed", st1 == 200, st1)
check("serial second start refused 507 (space promised to the first)", st2 == 507, st2)

s1, c1 = open_post(250 * MB)
check("multipart first post let in", c1 is None, c1)
s2, c2 = open_post(250 * MB)
check("multipart second post refused 507 while first still sending", c2 == 507, c2)
s2.close()
s1.close()
time.sleep(3)
s3, c3 = open_post(250 * MB)
check("hold released after first closed: third post let in", c3 is None, c3)
s3.close()
print("ALL PASS" if ok_all else "SOME FAILED")
sys.exit(0 if ok_all else 1)
