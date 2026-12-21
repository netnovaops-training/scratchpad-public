#!/usr/bin/env python3
"""Offline tests for home_geo.py: python3 -m unittest test_home_geo -v
A tiny MaxMind DB is built here by hand (one tree node, one record), so the reader is tested without the real file.
The real DB-IP file is checked by `home_geo.py --check` (geoip_update.sh runs it before installing a month)."""
import struct
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import home_geo


def s(x):
    b = x.encode()
    return bytes([(2 << 5) | len(b)]) + b


def dbl(v):
    return bytes([(3 << 5) | 8]) + struct.pack(">d", v)


def u(v, typ=6, size=4):
    return bytes([(typ << 5) | size]) + v.to_bytes(size, "big")


def m(pairs):
    out = bytes([(7 << 5) | len(pairs)])
    for k, v in pairs:
        out += s(k) + v
    return out


def tiny_db(path):
    """IPv4 tree, 24-bit records, one node: 0.0.0.0/1 -> the record, 128.0.0.0/1 -> no data."""
    rec = m([("city", m([("names", m([("en", s("Testville"))]))])),
             ("country", m([("iso_code", s("US"))])),
             ("location", m([("latitude", dbl(42.5)), ("longitude", dbl(-73.25))])),
             ("subdivisions", bytes([(0 << 5) | 1, 4]) + m([("names", m([("en", s("New York"))]))]))])
    tree = (1 + 16).to_bytes(3, "big") + (1).to_bytes(3, "big")
    meta = m([("node_count", u(1)), ("record_size", u(24, 5, 2)), ("ip_version", u(4, 5, 2)),
              ("database_type", s("Test-City"))])
    Path(path).write_bytes(tree + bytes(16) + rec + home_geo.META + meta)


class Geo(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = Path(self.tmp.name) / "t.mmdb"
        tiny_db(self.db)

    def tearDown(self):
        self.tmp.cleanup()

    def test_reader_finds_the_record(self):
        r = home_geo.Reader(self.db)
        self.assertEqual(r.meta["database_type"], "Test-City")
        self.assertEqual(home_geo.place_of(r.get("8.8.8.8")),
                         {"city": "Testville", "region": "New York", "country": "US", "lat": 42.5, "lon": -73.25})
        self.assertIsNone(r.get("200.1.1.1"))       # the empty half of the tree
        r.close()

    def test_home_classes(self):
        for ip in ("192.168.1.100", "10.0.0.5", "172.16.3.3", "100.64.0.13", "100.64.0.15", "127.0.0.1", "::1",
                   "fd7a:115c:a1e0::1", "fe80::1", "169.254.1.1", "0.0.0.0", "not an ip", "", "::ffff:192.168.1.1"):
            self.assertTrue(home_geo.is_home(ip), ip)
        for ip in ("8.8.8.8", "81.2.69.142", "2001:4860:4860::8888", "::ffff:8.8.4.4"):
            self.assertFalse(home_geo.is_home(ip), ip)

    def test_city_falls_back_and_never_raises(self):
        with mock.patch.object(home_geo, "DB", self.db), mock.patch.dict(home_geo._open, {"r": None, "mtime": None, "checked": 0}):
            self.assertEqual(home_geo.city("8.8.8.8")["city"], "Testville")
            self.assertIsNone(home_geo.city("192.168.1.100"))     # LAN: home, without a lookup
            self.assertIsNone(home_geo.city("200.1.1.1"))
        with mock.patch.object(home_geo, "DB", Path(self.tmp.name) / "missing.mmdb"), \
                mock.patch.dict(home_geo._open, {"r": None, "mtime": None, "checked": 0}):
            self.assertIsNone(home_geo.city("8.8.8.8"))

    def test_not_a_database(self):
        bad = Path(self.tmp.name) / "bad.mmdb"
        bad.write_bytes(b"\0" * 64)
        with self.assertRaises(ValueError):
            home_geo.Reader(bad)


if __name__ == "__main__":
    unittest.main()
