"""Fetch a shared link safely (12-22, Print Dammit Part 4: links -> picture; SSRF fix). Standard library only.

Ported from Novashare link_probe.py (T0889 step 3, which uses httpx): the same rules, written with http.client.
- Only http(s), and only PUBLIC addresses (no LAN, loopback, link-local, Tailscale 100.64/10, reserved).
- The name is resolved ONCE and the TCP connection goes to THAT address (no DNS rebinding); the real name is still
  sent as Host and as TLS SNI, and the certificate is checked against the real name.
- Redirects are followed by hand, at most 5, and each hop is checked again.
- At most 20 MB is read; 20 s per hop.
fetch(url) -> (final_url, content_type, bytes)   raises ValueError with a plain-words reason
"""
import http.client
import ipaddress
import socket
import time
import ssl
from urllib.parse import urljoin, urlparse

MAX_HOPS = 5
MAX_BYTES = 20_000_000
TIMEOUT = 20
UA = "Mozilla/5.0 (Linux; Android 14) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131 Mobile Safari/537.36 PrintDammit"


def _public_ip(host, port):
    try:
        infos = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    except OSError:
        raise ValueError("That link's website can't be found.")
    for fam, _, _, _, sa in infos:
        ip = ipaddress.ip_address(sa[0].split("%")[0])
        if not ip.is_global or ip in ipaddress.ip_network("100.64.0.0/10"):
            raise ValueError("That link can't be opened from the printer.")
    fam, _, _, _, sa = infos[0]
    return fam, sa[0]


class _Pinned(http.client.HTTPSConnection):
    def __init__(self, host, ip, port, fam, **kw):
        super().__init__(host, port, timeout=TIMEOUT, context=ssl.create_default_context(), **kw)
        self._ip, self._fam = ip, fam

    def connect(self):
        s = socket.socket(self._fam, socket.SOCK_STREAM)
        s.settimeout(TIMEOUT)
        s.connect((self._ip, self.port))
        self.sock = self._context.wrap_socket(s, server_hostname=self.host)   # SNI + cert check use the real name


class _PinnedPlain(http.client.HTTPConnection):
    def __init__(self, host, ip, port, fam):
        super().__init__(host, port, timeout=TIMEOUT)
        self._ip, self._fam = ip, fam

    def connect(self):
        s = socket.socket(self._fam, socket.SOCK_STREAM)
        s.settimeout(TIMEOUT)
        s.connect((self._ip, self.port))
        self.sock = s


def fetch(url):
    end = time.monotonic() + 60   # whole trip, all hops: the 20 s timeout is per read, so a slow drip could hold a thread (12-22)
    for _ in range(MAX_HOPS + 1):
        if time.monotonic() > end:
            raise ValueError("That website is too slow. Try again later.")
        p = urlparse(url)
        if p.scheme not in ("http", "https") or not p.hostname:
            raise ValueError("That isn't a web link.")
        port = p.port or (443 if p.scheme == "https" else 80)
        fam, ip = _public_ip(p.hostname, port)
        c = (_Pinned if p.scheme == "https" else _PinnedPlain)(p.hostname, ip, port, fam)
        try:
            c.request("GET", (p.path or "/") + (f"?{p.query}" if p.query else ""),
                      headers={"User-Agent": UA, "Accept": "*/*", "Accept-Encoding": "identity"})
            r = c.getresponse()
            if r.status in (301, 302, 303, 307, 308) and r.getheader("Location"):
                url = urljoin(url, r.getheader("Location"))
                continue
            if r.status >= 400:
                raise ValueError(f"That website said no ({r.status}).")
            n = int(r.getheader("Content-Length") or 0)
            if n > MAX_BYTES:
                raise ValueError("That file is too big to print from a link.")
            body = b""
            while len(body) <= MAX_BYTES and (part := r.read1(65536)):
                body += part
                if time.monotonic() > end:
                    raise ValueError("That website is too slow. Try again later.")
            if len(body) > MAX_BYTES:
                raise ValueError("That file is too big to print from a link.")
            return url, (r.getheader("Content-Type") or "").split(";")[0].strip().lower(), body
        except (OSError, http.client.HTTPException) as e:
            raise ValueError("That website didn't answer.") from e
        finally:
            c.close()
    raise ValueError("That link goes round in circles.")
