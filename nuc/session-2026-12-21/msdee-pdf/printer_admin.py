"""Printer update card for Jason (12-21, ticket P3-OPS-msdee-printer-admin-password-firmware-update).

Mom's Brother sits on its own cable to the Pi (link-local, no internet). Its web admin page has no firmware upload,
only "Check for new firmware", which makes the PRINTER download from Brother's server, optionally through a proxy.
So for the length of one check/install this module:
  1. starts a tiny proxy bound ONLY to the Pi's cable address (169.254.10.10:3128), letting through only Brother's
     hosts (CONNECT for https, plain GET for http); every host the printer asks for is logged for the card;
  2. logs in to the printer (password from /run/secrets/printer-admin, a 600 copy of Pass "Brother printer MsDee
     admin"; never printed or sent anywhere but the printer), turns its firmware proxy on, presses the button;
  3. afterwards turns the printer's proxy off again and stops the proxy (always, in finally).
Install waits up to 25 min for the version on /general/information.html to change.
Field names on the printer's forms are random-looking (B914...), so they are found by type/class, not by name.
Routes (Jason only; writes need app.py's CSRF check): GET /api/printer/fw, POST /api/printer/fw {action}.
"""
import http.cookiejar
import re
import select
import socket
import socketserver
import threading
import time
import urllib.parse
import urllib.request
from pathlib import Path

PRINTER = "http://169.254.116.228"
LISTEN = ("169.254.10.10", 3128)
ALLOW = (".brother.co.jp", ".brother.com", ".brother.jp", ".brother.eu", ".brother-usa.com")
JASON = {"user1@example.com", "user3@example.com"}
STATE = {"busy": False, "log": [], "result": "", "hosts": []}
LOCK = threading.Lock()


def note(msg):
    """One line for the card (kept short)."""
    STATE["log"] = (STATE["log"] + [time.strftime("%H:%M:%S ") + msg])[-30:]


def printer_base():
    """Printer URL from the host finder's printer.json (IP can change), else the known one."""
    try:
        import json
        ip = json.loads(Path("/papers/printer.json").read_text()).get("ip")
        return f"http://{ip}" if ip else PRINTER
    except (OSError, ValueError):
        return PRINTER


def versions():
    """{MAIN, SUB1, SUB5} from the public information page (no login)."""
    try:
        h = urllib.request.urlopen(printer_base() + "/general/information.html", timeout=8).read().decode("utf-8", "replace")
    except OSError:
        return {}
    t = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", h).replace("&#32;", " ").replace("&nbsp;", " "))
    return {k.upper(): m[1] for k in ("Main", "Sub1", "Sub5")
            if (m := re.search(rf"\b{k}(?:\s+Firmware\s+Version)?\s+([A-Z0-9][A-Z0-9.]+)", t, re.I))}


class Proxy(socketserver.ThreadingTCPServer):
    """Brother-only forward proxy on the cable address."""
    daemon_threads = True
    allow_reuse_address = True


class ProxyHandler(socketserver.StreamRequestHandler):
    def handle(self):
        line = self.rfile.readline(4096).decode("latin-1")
        hdrs = []
        while (h := self.rfile.readline(4096)) not in (b"\r\n", b"\n", b""):
            hdrs.append(h)
        try:
            method, target, _ = line.split(" ", 2)
        except ValueError:
            return
        host = (target.split(":")[0] if method == "CONNECT" else urllib.parse.urlsplit(target).hostname or "").lower()
        ok = any(host == a[1:] or host.endswith(a) for a in ALLOW)
        STATE["hosts"] = sorted(set(STATE["hosts"]) | {f"{host} {'ok' if ok else 'BLOCKED'}"})[-20:]
        if not ok:
            self.wfile.write(b"HTTP/1.1 403 Forbidden\r\nContent-Length: 0\r\n\r\n")
            return
        if method == "CONNECT":
            port = int(target.split(":")[1]) if ":" in target else 443
            up = socket.create_connection((host, port), timeout=30)
            self.wfile.write(b"HTTP/1.1 200 Connection established\r\n\r\n")
            self.wfile.flush()
        else:
            u = urllib.parse.urlsplit(target)
            up = socket.create_connection((host, u.port or 80), timeout=30)
            path = (u.path or "/") + (f"?{u.query}" if u.query else "")
            up.sendall(f"{method} {path} HTTP/1.1\r\n".encode() + b"".join(
                h for h in hdrs if not h.lower().startswith(b"proxy-")) + b"\r\n")
        a, b = self.connection, up
        try:
            while True:
                r, _, _ = select.select([a, b], [], [], 60)
                if not r:
                    break
                for s in r:
                    d = s.recv(65536)
                    if not d:
                        return
                    (b if s is a else a).sendall(d)
        finally:
            up.close()


def login():
    """Logged-in opener for the printer."""
    pw = Path("/run/secrets/printer-admin").read_text().strip()
    op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
    base = printer_base()
    page = op.open(base + "/general/status.html", timeout=10).read().decode("utf-8", "replace")
    form = hidden(page)
    box = re.search(r'type="password"[^>]*name="([^"]+)"', page)
    if not box:
        raise RuntimeError("no login box on the printer page")
    form[box[1]] = pw
    r = op.open(base + "/general/status.html", urllib.parse.urlencode(form).encode(), timeout=10).read().decode()
    if "logout" not in r.lower():
        raise RuntimeError("printer login failed")
    return op, base


def hidden(h, form_id=None):
    """Hidden inputs of a page (or of one form)."""
    if form_id and (m := re.search(rf'<form[^>]*id="{form_id}".*?</form>', h, re.S)):
        h = m[0]
    return {m[0]: m[1] for m in re.findall(r'<input type="hidden"[^>]*name="([^"]+)"[^>]*value="([^"]*)"', h)}


def set_proxy(op, base, on):
    """Turn the printer's firmware-update proxy on (pointing at the Pi) or off."""
    h = op.open(base + "/net/net/proxy.html", timeout=10).read().decode("utf-8", "replace")
    form = hidden(h, "proxy_form")
    radio = re.search(r'type="radio" name="([^"]+)" value="1"', h)
    hostf = re.search(r'class="hostAddress"[^>]*name="([^"]+)"', h)
    portf = re.search(r'class="port"[^>]*name="([^"]+)"', h)
    if not (radio and hostf and portf):
        raise RuntimeError("proxy form not found")
    form[radio[1]] = "1" if on else "0"
    form[hostf[1]] = LISTEN[0] if on else ""
    form[portf[1]] = str(LISTEN[1]) if on else "8080"
    op.open(base + "/net/net/proxy.html", urllib.parse.urlencode(form).encode(), timeout=15).read()


def press(op, base, install):
    """Press Check (or Install = ?pc=2) on the firmware page; returns the page text after."""
    h = op.open(base + "/admin/firmwareupdate.html", timeout=10).read().decode("utf-8", "replace")
    form = hidden(h, "autofrom")
    sw = re.search(r'type="radio" name="([^"]+)" value="1"', h)
    if sw:
        form[sw[1]] = "1"
    url = base + "/admin/firmwareupdate.html" + ("?pc=2" if install else "")
    r = op.open(url, urllib.parse.urlencode(form).encode(), timeout=120).read().decode("utf-8", "replace")
    t = re.sub(r"\s+", " ", re.sub(r"<script.*?</script>|<[^>]+>", " ", r, flags=re.S)).replace("&#32;", " ")
    return t.split("Firmware Update", 2)[-1][:600].strip()


def run(install):
    """One check or install, proxy up only for its length."""
    srv = None
    STATE.update(result="", hosts=[])
    try:
        srv = Proxy(LISTEN, ProxyHandler)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        note("proxy on (cable only, Brother only)")
        op, base = login()
        set_proxy(op, base, True)
        note("printer proxy set; pressing " + ("Install" if install else "Check"))
        before = versions()
        out = press(op, base, install)
        STATE["result"] = out
        if install:
            note("installing: printer restarts by itself; do not turn it off")
            for _ in range(150):   # 25 min
                time.sleep(10)
                v = versions()
                if v and v != before:
                    note(f"new version {v}")
                    break
            else:
                note("version unchanged after 25 min")
        else:
            time.sleep(20)   # the check talks to Brother after the click
            STATE["result"] = press_status(op, base) or out
        try:
            op, base = login()
            set_proxy(op, base, False)
            note("printer proxy off")
        except Exception as e:  # noqa: BLE001  printer may still be restarting after an install
            note(f"could not turn printer proxy off yet: {str(e)[:80]}")
    except Exception as e:  # noqa: BLE001  shown on the card
        note(f"stopped: {str(e)[:120]}")
    finally:
        if srv:
            srv.shutdown()
            srv.server_close()
            note("proxy off")
        STATE["busy"] = False


def press_status(op, base):
    """Firmware page text after a check (the printer shows the answer there)."""
    h = op.open(base + "/admin/firmwareupdate.html", timeout=10).read().decode("utf-8", "replace")
    t = re.sub(r"\s+", " ", re.sub(r"<script.*?</script>|<[^>]+>", " ", h, flags=re.S)).replace("&#32;", " ")
    return t.split("Firmware Update", 2)[-1][:600].strip()


def get(h, path, email):
    """GET /api/printer/fw: card data (Jason only)."""
    if path != "/api/printer/fw":
        return False
    if email not in JASON:
        h.send(403, {"error": "Jason only"})
        return True
    h.send(200, {"versions": versions(), **STATE})
    return True


def post(h, path, body, email):
    """POST /api/printer/fw {action: check|install} (Jason only)."""
    if path != "/api/printer/fw":
        return False
    if email not in JASON:
        h.send(403, {"error": "Jason only"})
        return True
    act = body.get("action")
    if act not in ("check", "install"):
        h.send(400, {"error": "check or install"})
        return True
    with LOCK:
        if STATE["busy"]:
            h.send(409, {"error": "already running"})
            return True
        STATE["busy"] = True
    STATE["log"] = []
    threading.Thread(target=run, args=(act == "install",), daemon=True).start()
    h.send(202, {"ok": True})
    return True
