#!/usr/bin/env python3
"""home_geo.py - IP address -> city, from the vendored DB-IP Lite city database (v2.2, 2026-11-24).

Jason's brief: "weather by the visitor's location: offline GeoIP city database (DB-IP Lite city, CC BY 4.0, monthly
download, vendored on the NUC; credit line in the page footer), looked up per request from the real client IP ...
never stored or logged; private, LAN, Tailscale and CGNAT IPs fall back to home (Clifton Park)."

WHY A READER HERE: the NUC has no maxminddb module (checked 11-24: ModuleNotFoundError) and nothing gets pip-installed
for one lookup. The MaxMind DB format is small and documented (https://maxmind.github.io/MaxMind-DB/): a binary search
tree over the address bits, then a typed data section. This file reads it with mmap (the 120 MB file is never loaded
into memory) and decodes only the record it lands on.

PRIVACY: city() takes an address and returns {"city", "region", "country", "lat", "lon"} or None. Nothing is kept:
no cache keyed by address, no log line, no file. Callers cache by CITY, never by address.
HOME FALLBACK: is_home() is True for loopback, private (RFC 1918, fc00::/7), link-local, Tailscale/CGNAT
100.64.0.0/10, and anything not global: the page then shows the home weather.

  python3 home_geo.py --check FILE    metadata + sanity lookups (geoip_update.sh runs it before installing a file)
OUTCOME: test_home_geo.py (decoder on hand-built bytes, the fallback classes) + --check against the real DB 11-24.
"""
import ipaddress
import mmap
import os
import struct
import sys
import threading
import time
from pathlib import Path

DB = Path.home() / "nuc-homelab/geoip/dbip-city-lite.mmdb"
META = b"\xab\xcd\xefMaxMind.com"
CGNAT = ipaddress.ip_network("100.64.0.0/10")          # Tailscale lives here too


def is_home(ip):
    """True when the address says nothing about where the visitor is (LAN, Tailscale, CGNAT, loopback, junk)."""
    try:
        a = ipaddress.ip_address(str(ip).split("%")[0])
    except ValueError:
        return True
    if isinstance(a, ipaddress.IPv6Address) and a.ipv4_mapped:
        a = a.ipv4_mapped
    if isinstance(a, ipaddress.IPv4Address) and a in CGNAT:
        return True
    return not a.is_global


class Reader:
    """A MaxMind DB file, read through mmap. Thread-safe for lookups (read-only)."""

    def __init__(self, path):
        self.path = str(path)
        with open(self.path, "rb") as f:
            self.buf = mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ)
        i = self.buf.rfind(META, max(0, len(self.buf) - 128 * 1024))
        if i < 0:
            raise ValueError("not a MaxMind DB file")
        self.meta, _ = self._decode(i + len(META), i + len(META))
        self.nodes = int(self.meta["node_count"])
        self.rsize = int(self.meta["record_size"])
        if self.rsize not in (24, 28, 32):
            raise ValueError("unsupported record size")
        self.nbytes = self.rsize * 2 // 8
        self.tree = self.nodes * self.nbytes
        self.data = self.tree + 16                          # 16 zero bytes separate the tree from the data
        self.v6 = int(self.meta["ip_version"]) == 6
        self._v4 = 0
        if self.v6:                                         # IPv4 lives under ::/96 in an IPv6 tree
            for _ in range(96):
                if self._v4 >= self.nodes:
                    break
                self._v4 = self._rec(self._v4, 0)

    def close(self):
        self.buf.close()

    # ---- the tree
    def _rec(self, node, bit):
        b, o = self.buf, node * self.nbytes
        if self.rsize == 24:
            o += bit * 3
            return int.from_bytes(b[o:o + 3], "big")
        if self.rsize == 28:
            mid = b[o + 3]
            if bit == 0:
                return ((mid & 0xF0) << 20) | int.from_bytes(b[o:o + 3], "big")
            return ((mid & 0x0F) << 24) | int.from_bytes(b[o + 4:o + 7], "big")
        o += bit * 4
        return int.from_bytes(b[o:o + 4], "big")

    def get(self, ip):
        """-> the decoded record for ip, or None."""
        a = ipaddress.ip_address(ip)
        if isinstance(a, ipaddress.IPv6Address) and a.ipv4_mapped:
            a = a.ipv4_mapped
        if a.version == 6 and not self.v6:
            return None
        bits = a.max_prefixlen
        n = int(a)
        node = self._v4 if (a.version == 4 and self.v6) else 0
        for i in range(bits):
            if node >= self.nodes:
                break
            node = self._rec(node, (n >> (bits - 1 - i)) & 1)
        if node == self.nodes or node < self.nodes:       # == : no data; < : ran out of bits
            return None
        off = node - self.nodes - 16 + self.data
        if off >= len(self.buf):
            raise ValueError("corrupt tree pointer")
        return self._decode(off, self.data)[0]

    # ---- the data section
    def _decode(self, off, base):
        """-> (value, next offset). base = where data-section pointers count from."""
        b = self.buf
        ctrl = b[off]
        off += 1
        typ = ctrl >> 5
        if typ == 1:                                          # pointer
            ss = (ctrl >> 3) & 3
            v = ctrl & 7
            if ss == 0:
                p = (v << 8) | b[off]; off += 1
            elif ss == 1:
                p = ((v << 16) | int.from_bytes(b[off:off + 2], "big")) + 2048; off += 2
            elif ss == 2:
                p = ((v << 24) | int.from_bytes(b[off:off + 3], "big")) + 526336; off += 3
            else:
                p = int.from_bytes(b[off:off + 4], "big"); off += 4
            return self._decode(base + p, base)[0], off
        if typ == 0:                                          # extended type
            typ = 7 + b[off]
            off += 1
        size = ctrl & 0x1F
        if size == 29:
            size = 29 + b[off]; off += 1
        elif size == 30:
            size = 285 + int.from_bytes(b[off:off + 2], "big"); off += 2
        elif size == 31:
            size = 65821 + int.from_bytes(b[off:off + 3], "big"); off += 3
        if typ == 2:                                          # utf-8 string
            return b[off:off + size].decode("utf-8", "replace"), off + size
        if typ == 3:                                          # double
            return struct.unpack(">d", b[off:off + 8])[0], off + 8
        if typ == 4:                                          # bytes
            return bytes(b[off:off + size]), off + size
        if typ in (5, 6, 9, 10):                              # unsigned ints
            return int.from_bytes(b[off:off + size], "big"), off + size
        if typ == 8:                                          # int32
            return int.from_bytes(b[off:off + size], "big", signed=size == 4), off + size
        if typ == 7:                                          # map
            out = {}
            for _ in range(size):
                k, off = self._decode(off, base)
                v, off = self._decode(off, base)
                out[k] = v
            return out, off
        if typ == 11:                                         # array
            out = []
            for _ in range(size):
                v, off = self._decode(off, base)
                out.append(v)
            return out, off
        if typ == 14:                                         # boolean (value in size)
            return bool(size), off
        if typ == 15:                                         # float
            return struct.unpack(">f", b[off:off + 4])[0], off + 4
        raise ValueError(f"unknown data type {typ}")


def _name(d):
    return ((d or {}).get("names") or {}).get("en") if isinstance(d, dict) else None


def place_of(rec):
    """A DB-IP / MaxMind city record -> {"city", "region", "country", "lat", "lon"} or None (no coordinates)."""
    if not isinstance(rec, dict):
        return None
    loc = rec.get("location") or {}
    lat, lon = loc.get("latitude"), loc.get("longitude")
    if not isinstance(lat, (int, float)) or not isinstance(lon, (int, float)):
        return None
    subs = rec.get("subdivisions") or []
    return {"city": _name(rec.get("city")), "region": _name(subs[0]) if subs else None,
            "country": (rec.get("country") or {}).get("iso_code"), "lat": round(float(lat), 3), "lon": round(float(lon), 3)}


_lock = threading.Lock()
_open = {"r": None, "mtime": None, "checked": 0.0}


def _reader():
    """The open database; re-opened when geoip_update.sh replaced the file (checked at most once a minute)."""
    with _lock:
        now = time.time()
        if _open["r"] is not None and now - _open["checked"] < 60:
            return _open["r"]
        _open["checked"] = now
        try:
            m = os.stat(DB).st_mtime
        except OSError:
            return _open["r"]
        if m != _open["mtime"]:
            old = _open["r"]
            _open["r"], _open["mtime"] = Reader(DB), m
            if old is not None:
                old.close()
        return _open["r"]


def city(ip):
    """-> place dict for a public address, or None (home fallback, no database, not found). Never raises."""
    if is_home(ip):
        return None
    try:
        r = _reader()
        return place_of(r.get(str(ip).split("%")[0])) if r else None
    except (ValueError, OSError, IndexError, struct.error):
        return None


def check(path):
    """geoip_update.sh's gate: the file opens, says it is a city database, and well-known public resolvers land on
    the right country. Prints counts and countries only."""
    r = Reader(path)
    t = str(r.meta.get("database_type", ""))
    assert "city" in t.lower(), f"not a city database: {t}"
    assert r.nodes > 100000, "tree too small"
    got = {ip: (place_of(r.get(ip)) or {}).get("country") for ip in ("8.8.8.8", "1.1.1.1", "9.9.9.9")}
    assert got["8.8.8.8"] == "US", got
    assert all(got.values()), got
    print(f"ok: {t}, {r.nodes} nodes, built {time.strftime('%Y-%m-%d', time.gmtime(int(r.meta.get('build_epoch', 0))))}, "
          f"sample countries {sorted(set(got.values()))}")
    r.close()


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--check":
        check(sys.argv[2])
    else:
        print(__doc__)
