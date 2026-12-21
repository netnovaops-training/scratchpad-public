#!/usr/bin/env python3
"""abyss-rb supervisor: one throwaway browser session per container life (Abyss Stream, 2026-11-24).

Idle: only this process runs (no X server, no browser). Abyss (and only Abyss: shared secret ABYSS_RB_SECRET in the
X-Rb-Secret header, constant-time compare) calls, over the internal docker network:

    GET  /healthz   {"ok": true}                     no secret; the compose healthcheck
    GET  /state     {"state": "idle"|"busy"|"done"}
    POST /start     {id, key, rb, w, h} -> starts Xvfb, x11vnc (localhost, mouse only, no clipboard), websockify
                    (Basic auth with a per-session pair returned to Abyss) and Chromium kiosk; answers
                    {ws_user, ws_pass, ws_port}
    POST /stop      kills everything, wipes /tmp/rb and EXITS; `restart: always` gives a fresh container

How the key reaches Chromium (documented choice): never in argv or env. /start writes a one-line HTML file in the
tmpfs (/tmp/rb/go-<random>.html, mode 600) whose <meta http-equiv=refresh> sends Chromium to
http://abyss:8300/v/<id>?rb=<token>#k=<key>. Chromium's argv holds only that file's path. The file is deleted 15 s
later (or at stop). No DevTools/remote-debugging is used (both are off by policy). The fragment never goes to a
server; the viewer page removes it from the address bar at once.

Secure context: http://abyss:8300 is plain HTTP on the internal network, where Chromium hides crypto.subtle (the
viewer needs WebCrypto). The managed policy OverrideSecurityRestrictionsOnInsecureOrigin names that one origin as
secure (2026-11-24: without it the member's viewer stopped before fetching anything and the stream stayed black).

Hardening: this process makes itself non-dumpable (prctl PR_SET_DUMPABLE 0), so a same-uid child (Chromium) cannot
read its memory or /proc/<pid>/environ, where the secret is; children get a clean environment without the secret.
Chromium runs with --no-sandbox: its own sandbox needs user namespaces, which docker's default seccomp profile and
cap_drop ALL refuse. The container is the sandbox: non-root, read-only, no capabilities, no-new-privileges, an
internal network with no internet, 512 MB, 1 CPU, 256 pids. Any child that dies ends the session (stop + exit).
Hard cap: RB_CAP seconds (default 600) + 15 s, then stop, whatever Abyss says.
"""
import ctypes
import hmac
import json
import os
import re
import secrets
import shutil
import signal
import socket
import subprocess
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

SECRET = os.environ.pop("ABYSS_RB_SECRET", "").strip()
ABYSS = os.environ.get("ABYSS_URL", "http://abyss:8300").rstrip("/")
CAP = int(os.environ.get("RB_CAP", "600"))
RUN = "/tmp/rb"                                   # literal path, tmpfs; wiped at stop
ID_RE = re.compile(r"^[A-Za-z0-9_-]{22}$")
KEY_RE = re.compile(r"^[A-Za-z0-9_-]{43}$")
RB_RE = re.compile(r"^[A-Za-z0-9_-]{40,64}$")
CHROMIUM = "/usr/lib/chromium/chromium"
CLEAN_ENV = {"PATH": "/usr/bin:/bin", "HOME": RUN + "/home", "DISPLAY": ":1", "LANG": "C.UTF-8",
             "XDG_CONFIG_HOME": RUN + "/home/.config", "XDG_CACHE_HOME": RUN + "/home/.cache",
             "FONTCONFIG_PATH": "/etc/fonts"}
state = {"s": "idle", "procs": [], "started": 0.0}
lock = threading.Lock()


def no_dump():
    """PR_SET_DUMPABLE = 4, value 0: /proc/<this pid>/{environ,mem} become unreadable to same-uid processes."""
    try:
        ctypes.CDLL(None).prctl(4, 0, 0, 0, 0)
    except (OSError, AttributeError):
        pass


def say(*a):
    print("abyss-rb:", *a, flush=True)                # never the key, the rb token or the secret


DEBUG = os.environ.get("RB_DEBUG") == "1"        # sandbox only: children's output to /tmp/rb/<name>.log


def spawn(argv, name):
    out = open(RUN + "/" + name + ".log", "ab") if DEBUG else subprocess.DEVNULL
    p = subprocess.Popen(argv, env=CLEAN_ENV, stdin=subprocess.DEVNULL, stdout=out,
                         stderr=out, start_new_session=True, close_fds=True)
    state["procs"].append((name, p))
    return p


def wait_for(cond, secs):
    end = time.time() + secs
    while time.time() < end:
        if cond():
            return True
        time.sleep(0.05)
    return False


def port_open(port):
    with socket.socket() as s:
        s.settimeout(0.2)
        return s.connect_ex(("127.0.0.1", port)) == 0


def stop_and_exit(why):
    """Kill every child's process group, wipe the tmpfs folder, exit. Docker restarts a fresh container."""
    say("stop:", why)
    for _, p in state["procs"]:
        try:
            os.killpg(p.pid, signal.SIGKILL)
        except OSError:
            pass
    shutil.rmtree(RUN, ignore_errors=True)
    os._exit(0)


def start(j):
    w = max(320, min(1280, int(j.get("w") or 800)))
    h = max(320, min(1280, int(j.get("h") or 600)))
    os.makedirs(RUN + "/home", mode=0o700, exist_ok=True)
    # Xvfb running as non-root cannot create its socket folder (seen 2026-11-24: "euid != 0, directory
    # /tmp/.X11-unix will not be created"), so it is made here, in the tmpfs.
    os.makedirs("/tmp/.X11-unix", mode=0o1777, exist_ok=True)
    spawn(["Xvfb", ":1", "-screen", "0", "%dx%dx24" % (w, h), "-nolisten", "tcp", "-nocursor", "-dpi", "96"], "xvfb")
    if not wait_for(lambda: os.path.exists("/tmp/.X11-unix/X1"), 10):
        raise RuntimeError("xvfb")
    # x11vnc: localhost only (websockify is its only client), one viewer then exit, mouse moves + clicks only
    # (no keys, no clipboard, no file transfer: -input MB; file transfer is off unless asked for).
    spawn(["x11vnc", "-display", ":1", "-localhost", "-rfbport", "5900", "-once", "-nopw", "-norc", "-quiet",
           "-input", "MB", "-noclipboard", "-nosetclipboard", "-nosel", "-noprimary", "-noxrecord", "-nossl",
           "-noxdamage", "-cursor", "arrow"], "x11vnc")
    user, pw = "rb", secrets.token_urlsafe(24)
    spawn(["websockify", "--auth-plugin", "websockify.auth_plugins.BasicHTTPAuth", "--auth-source",
           "%s:%s" % (user, pw), "0.0.0.0:6080", "127.0.0.1:5900"], "websockify")
    if not wait_for(lambda: port_open(5900) and port_open(6080), 10):
        raise RuntimeError("vnc")
    go = "%s/go-%s.html" % (RUN, secrets.token_hex(8))
    target = "%s/v/%s?rb=%s#k=%s" % (ABYSS, j["id"], j["rb"], j["key"])     # all three are [A-Za-z0-9_-] only
    fd = os.open(go, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w") as f:
        f.write('<!doctype html><meta http-equiv="refresh" content="0;url=%s">' % target)
    target = ""
    spawn([CHROMIUM, "--no-sandbox", "--kiosk", "--incognito", "--no-first-run", "--no-default-browser-check",
           "--disable-dev-shm-usage", "--disable-gpu", "--disable-extensions", "--disable-sync",
           "--disable-background-networking", "--disable-component-update", "--disable-default-apps",
           "--disable-breakpad", "--noerrdialogs", "--disable-session-crashed-bubble", "--password-store=basic",
           "--disable-features=Translate,MediaRouter,OptimizationHints,AutofillServerCommunication",
           "--autoplay-policy=no-user-gesture-required", "--renderer-process-limit=1", "--deny-permission-prompts",
           "--overscroll-history-navigation=0", "--window-position=0,0", "--window-size=%d,%d" % (w, h),
           "--user-data-dir=" + RUN + "/profile", "--disk-cache-dir=" + RUN + "/cache", "file://" + go], "chromium")
    threading.Timer(15, lambda: os.path.exists(go) and os.remove(go)).start()
    return {"ws_user": user, "ws_pass": pw, "ws_port": 6080}


def watchdog():
    """Any child gone, or the hard cap reached: end the session."""
    while True:
        time.sleep(1)
        if state["s"] != "busy":
            continue
        if time.time() - state["started"] > CAP + 15:
            stop_and_exit("cap")
        for name, p in state["procs"]:
            if p.poll() is not None:
                stop_and_exit(name + " exited")


class H(BaseHTTPRequestHandler):
    server_version = "abyss-rb"
    sys_version = ""

    def log_message(self, *a):                     # no access log (bodies hold keys; paths are boring)
        pass

    def reply(self, code, obj):
        b = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def authed(self):
        got = (self.headers.get("X-Rb-Secret") or "").encode()
        return len(SECRET) >= 32 and hmac.compare_digest(got, SECRET.encode())

    def do_GET(self):
        if self.path == "/healthz":
            return self.reply(200, {"ok": True})
        if not self.authed():
            return self.reply(403, {"error": "no"})
        if self.path == "/state":
            return self.reply(200, {"state": state["s"]})
        self.reply(404, {"error": "not found"})

    def do_POST(self):
        if not self.authed():
            return self.reply(403, {"error": "no"})
        n = int(self.headers.get("Content-Length") or 0)
        if n > 4096:
            return self.reply(413, {"error": "too big"})
        try:
            j = json.loads(self.rfile.read(n) or b"{}")
            assert isinstance(j, dict)
        except (ValueError, AssertionError):
            return self.reply(400, {"error": "bad json"})
        if self.path == "/stop":
            self.reply(200, {"ok": True})
            self.wfile.flush()
            threading.Thread(target=stop_and_exit, args=("asked",), daemon=True).start()
            return
        if self.path != "/start":
            return self.reply(404, {"error": "not found"})
        if not (ID_RE.match(str(j.get("id", ""))) and KEY_RE.match(str(j.get("key", "")))
                and RB_RE.match(str(j.get("rb", "")))):
            return self.reply(400, {"error": "bad start"})
        with lock:
            if state["s"] != "idle":
                return self.reply(409, {"error": "busy"})
            state["s"], state["started"] = "busy", time.time()
        try:
            out = start(j)
        except Exception as e:                      # never print j (it holds the key)
            say("start failed:", type(e).__name__)
            self.reply(500, {"error": "start failed"})
            threading.Thread(target=stop_and_exit, args=("start failed",), daemon=True).start()
            return
        j.clear()
        say("session started")
        self.reply(200, out)


def main():
    no_dump()
    if len(SECRET) < 32:
        say("ABYSS_RB_SECRET missing or short: /state and /start refuse everything")
    shutil.rmtree(RUN, ignore_errors=True)
    signal.signal(signal.SIGTERM, lambda *_: stop_and_exit("SIGTERM"))
    threading.Thread(target=watchdog, daemon=True).start()
    ThreadingHTTPServer(("0.0.0.0", 8090), H).serve_forever()


if __name__ == "__main__":
    main()
