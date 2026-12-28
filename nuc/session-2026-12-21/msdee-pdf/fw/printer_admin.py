"""Printer update card for Jason (12-21, tickets P3-OPS-msdee-printer-admin-password-firmware-update, 1413).

ONE button (Jason 12-21: "a button that checks for it and if there is one updates to grab it"; no extra pages):
  POST /api/printer/fw {action:"update"} -> check Brother's server; if a newer firmware is offered, install it at once.
  POST /api/printer/fw {action:"check"}  -> check only (weekly host cron; never installs).
  GET  /api/printer/fw                   -> card data: versions, plain status line, log, hosts the printer asked for.
Both routes are Jason only (403 for anyone else, so Mom never sees the card); writes go through app.py's CSRF check.

Mom's Brother sits on its own cable to the Pi (link-local, no internet). Its admin page has no firmware upload, only
"Check for new firmware", which makes the PRINTER download from Brother through an optional proxy. For one run:
  1. a tiny proxy listens ONLY on the Pi's cable address (169.254.10.10:3128) and lets through only Brother hosts
     (ALLOW); every host asked for is listed on the card ("BLOCKED" = add it to ALLOW if it is really Brother's);
  2. log in (password from /run/secrets/printer-admin, a 600 copy of Pass "Brother printer MsDee admin"; never
     printed), turn the printer's proxy on, press Check, poll /admin/firmwareupdate.cgi like Brother's own
     firmwareupdate.js does (status 1 = working, 2 = finished -> ?pc=4, <0 -> ?pc=2), read the answer page;
  3. if the answer page offers the update (Brother's update_submit button) and action is "update": press Install
     (?pc=2) and wait up to 25 min for the version to change (the printer restarts by itself);
  4. always: printer proxy off, local proxy stopped (finally).
Versions: the public information page only says "ZC" (no number) and has no SUB5, so the full versions are read from
the logged-in firmware page (MAIN ZC2403082049 / SUB1 1.13 / SUB5 2.04 on 12-21) and cached in
/papers/printer-fw.json, so loading the card never logs in to the printer.
Tested 12-21: parse on a saved copy of the firmware page (python3 printer_admin.py --parse-test fw-sample.html).
"""
import html
import http.cookiejar
import json
import re
import select
import socket
import socketserver
import sys
import threading
import time
import urllib.parse
import urllib.request
from pathlib import Path

PRINTER = "http://169.254.116.228"
LISTEN = ("169.254.10.10", 3128)
ALLOW = (".brother.co.jp", ".brother.com", ".brother.jp", ".brother.eu", ".brother-usa.com")
JASON = {"user1@example.com", "user3@example.com"}
CACHE = Path("/papers/printer-fw.json")
STATE = {"busy": False, "log": [], "result": "", "hosts": [], "status": ""}
LOCK = threading.Lock()


def note(msg, status=None):
    """One line for the card log (last 30 kept); status = the big plain line on the card."""
    STATE["log"] = (STATE["log"] + [time.strftime("%H:%M:%S ") + msg])[-30:]
    if status:
        STATE["status"] = status


def printer_base():
    """Printer URL from the host finder's printer.json (IP can change), else the known one."""
    try:
        ip = json.loads(Path("/papers/printer.json").read_text()).get("ip")
        return f"http://{ip}" if ip else PRINTER
    except (OSError, ValueError):
        return PRINTER


def text_of(h):
    """Visible text of a printer page: scripts dropped, tags to spaces, &#32;/&nbsp; decoded, spaces squeezed."""
    t = re.sub(r"<script.*?</script>|<[^>]+>", " ", h, flags=re.S)
    return re.sub(r"\s+", " ", html.unescape(t)).strip()


def parse_versions(h, new=False):
    """{MAIN, SUB1, SUB5} installed (or, new=True, the "New Firmware Version" Brother offers) from a firmware page."""
    t = text_of(h)
    t = t.split("New Firmware Version", 1)[1 if new else 0] if (not new or "New Firmware Version" in t) else ""
    t = t.split("Firmware Update", 1)[0] if new else t
    return {m[0].upper(): m[1] for m in re.findall(r"\b(MAIN|SUB\d)\s+([A-Z0-9][A-Z0-9.]*)", t)}


def offers_update(h):
    """True when the printer's answer page has the Install button (Brother's update_submit = a newer firmware)."""
    return re.search(r'onclick="update_submit\(\);?"', h) is not None


def load_cache():
    """Last known versions + last check result (so the card loads without logging in)."""
    try:
        return json.loads(CACHE.read_text())
    except (OSError, ValueError):
        return {}


def save_cache(**kw):
    """Merge kw into the cache file (atomic write)."""
    c = load_cache()
    c.update(kw)
    tmp = CACHE.with_suffix(".tmp")
    tmp.write_text(json.dumps(c))
    tmp.replace(CACHE)


class Proxy(socketserver.ThreadingTCPServer):
    """Brother-only forward proxy on the cable address."""
    daemon_threads = True
    allow_reuse_address = True


class ProxyHandler(socketserver.StreamRequestHandler):
    """CONNECT (https) or plain GET, only to ALLOW hosts; every host asked for is recorded for the card."""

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
        STATE["last_net"] = time.time()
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
                    STATE["last_net"] = time.time()
        finally:
            up.close()


def login():
    """Logged-in opener for the printer."""
    pw = Path("/run/secrets/printer-admin").read_text().strip()
    op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
    base = printer_base()
    # Brother's pages reject a form POST unless Referer is that same page ("Your request was rejected"): found
    # 12-21, when Check and the proxy setting were silently refused and the card said "Up to date".
    op.addheaders = [("Referer", base + "/general/status.html")]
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
    op.addheaders = [("Referer", base + "/net/net/proxy.html")]   # must be the page itself (tested 12-21)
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
    # The printer refuses the form unless the (empty) user name + both password boxes are sent too (tested 12-21).
    for m in re.findall(r'class="(?:userName|password)"[^>]*name="([^"]+)"', h):
        form[m] = ""
    op.open(base + "/net/net/proxy.html", urllib.parse.urlencode(form).encode(), timeout=15).read()
    back = op.open(base + "/net/net/proxy.html", timeout=10).read().decode("utf-8", "replace")
    if re.search(rf'name="{radio[1]}" value="{1 if on else 0}"\s+checked', back) is None:
        raise RuntimeError("printer did not take the proxy setting")


def fw_page(op, base, query=""):
    """Raw firmware page (optionally ?pc=N)."""
    return op.open(base + "/admin/firmwareupdate.html" + query, timeout=20).read().decode("utf-8", "replace")


def submit(op, base, install):
    """Submit the autofrom form like Brother's check_submit() / update_submit() buttons do."""
    op.addheaders = [("Referer", base + "/admin/firmwareupdate.html")]   # must be the page itself (tested 12-21)
    h = fw_page(op, base)
    form = hidden(h, "autofrom")
    sw = re.search(r'type="radio" name="([^"]+)" value="1"', h)
    if sw:
        form[sw[1]] = "1"          # "Firmware Update: Enabled"
    url = base + "/admin/firmwareupdate.html" + ("?pc=2" if install else "")
    r = op.open(url, urllib.parse.urlencode(form).encode(), timeout=120).read().decode("utf-8", "replace")
    if "request was rejected" in text_of(r):
        raise RuntimeError("printer rejected the button press")
    return r


def wait_status(op, base, minutes=3):
    """Wait for the printer to finish talking to Brother, then return its answer page (?pc=5).

    Tested 12-21: firmwareupdate.cgi keeps saying {"status": 2} from the LAST check, and ?pc=5 keeps the last answer,
    so reading them right away gives a stale (or "Failed to connect") answer. The check is done once the printer has
    used the proxy and then been quiet for 15 s (it makes 3-4 short calls to firmverup/connections.brother.com).
    """
    t0 = time.time()
    while time.time() - t0 < minutes * 60:
        time.sleep(5)
        last = STATE.get("last_net", 0)
        if last > t0 and time.time() - last > 15:
            break
        if not last > t0 and time.time() - t0 > 60:
            raise RuntimeError("the printer did not contact Brother")
    return fw_page(op, base, "?pc=5")


def answer(h):
    """The printer's own words from an answer page, short."""
    t = text_of(h).split("Firmware Update", 2)[-1]
    return t.split("Copyright", 1)[0].strip()[:400]


def run(install_if_new):
    """One check (and install when offered and asked); proxy up only for its length."""
    srv = None
    STATE.update(result="", hosts=[], last_net=0)
    try:
        srv = Proxy(LISTEN, ProxyHandler)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        note("proxy on (cable only, Brother only)", "Checking with Brother…")
        op, base = login()
        before = parse_versions(fw_page(op, base))
        if before:
            save_cache(versions=before)
        set_proxy(op, base, True)
        submit(op, base, install=False)
        page = wait_status(op, base)
        STATE["result"] = answer(page)
        new = offers_update(page)
        offered = parse_versions(page, new=True) if new else {}
        save_cache(checked=time.strftime("%Y-%m-%d %H:%M"), new_available=new, offered=offered, said=STATE["result"])
        if "postError" in page:
            note("printer reported an error", "Could not check: " + STATE["result"][:120])
        elif not new:
            blocked = "BLOCKED" in " ".join(STATE["hosts"])
            note("no update offered", "Could not reach Brother (see Hosts)" if blocked else "Up to date")
        elif not install_if_new:
            note(f"update offered {offered} (check only)",
                 f"New version {offered.get('MAIN', '')} ready: press the button to install")
        else:
            note(f"update offered {offered}: installing",
                 f"Installing {offered.get('MAIN', 'the new version')}… do not turn the printer off")
            submit(op, base, install=True)
            for i in range(150):   # 25 min
                time.sleep(10)
                if i == 6:
                    STATE["status"] = "Printer restarting (about 5 min)…"
                try:
                    op, base = login()
                    v = parse_versions(fw_page(op, base))
                except Exception:  # noqa: BLE001  printer is restarting; keep waiting
                    continue
                if v and v != before:
                    save_cache(versions=v, new_available=False)
                    note(f"new version {v}", "Done: now " + v.get("MAIN", "?"))
                    break
            else:
                note("version unchanged after 25 min", "Update did not finish: version unchanged")
        try:
            op, base = login()
            set_proxy(op, base, False)
            note("printer proxy off")
        except Exception as e:  # noqa: BLE001  printer may still be restarting after an install
            note(f"could not turn printer proxy off yet: {str(e)[:80]}")
    except Exception as e:  # noqa: BLE001  shown on the card
        note(f"stopped: {str(e)[:120]}", "Stopped: " + str(e)[:80])
    finally:
        if srv:
            srv.shutdown()
            srv.server_close()
            note("proxy off")
        STATE["busy"] = False


def start(action):
    """Start one run in the background; False if one is already running."""
    with LOCK:
        if STATE["busy"]:
            return False
        STATE.update(busy=True, log=[], status="Starting…")
    threading.Thread(target=run, args=(action == "update",), daemon=True).start()
    return True


def get(h, path, email):
    """GET /api/printer/fw: card data (Jason only). GET /api/maint: last nightly self-update report (12-21, G7)."""
    if path == "/api/maint":
        if email not in JASON:
            h.send(403, {"error": "Jason only"})
            return True
        try:
            h.send(200, json.loads(Path("/papers/maint.json").read_text()))
        except (OSError, ValueError):
            h.send(200, {"day": "", "ok": False, "failed": [{"step": "report", "ok": False,
                                                              "detail": "no report yet"}], "steps": []})
        return True
    if path != "/api/printer/fw":
        return False
    if email not in JASON:
        h.send(403, {"error": "Jason only"})
        return True
    c = load_cache()
    h.send(200, {"versions": c.get("versions", {}), "checked": c.get("checked", ""),
                 "new_available": c.get("new_available", False), "offered": c.get("offered", {}),
                 **{k: v for k, v in STATE.items() if k != "last_net"}})
    return True


def post(h, path, body, email):
    """POST /api/printer/fw {action: update|check} (Jason only)."""
    if path != "/api/printer/fw":
        return False
    if email not in JASON:
        h.send(403, {"error": "Jason only"})
        return True
    act = body.get("action")
    if act not in ("update", "check"):
        h.send(400, {"error": "update or check"})
        return True
    if not start(act):
        h.send(409, {"error": "already running"})
        return True
    h.send(202, {"ok": True})
    return True


if __name__ == "__main__":
    if sys.argv[1:2] == ["--parse-test"]:
        p = Path(sys.argv[2]).read_text()
        v = parse_versions(p)
        print(v, "offers_update:", offers_update(p))
        assert v.get("MAIN", "").startswith("ZC") and len(v["MAIN"]) > 2 and "SUB5" in v, v
        print("ok")
    elif sys.argv[1:2] == ["--check-only"]:   # weekly host cron (never installs)
        run(install_if_new=False)
        print(STATE["status"], load_cache().get("new_available"))
    elif sys.argv[1:2] == ["--versions"]:     # seed the cache once
        o, b = login()
        print(save_cache(versions=parse_versions(fw_page(o, b))) or load_cache().get("versions"))
