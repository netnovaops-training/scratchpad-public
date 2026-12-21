#!/usr/bin/env python3
"""test_tickets_perf.py - tickets_perf address matching, bands and the empty cases, on a temp lighthouse.json."""
import json
import pathlib
import tempfile
import unittest

import tickets_perf as tp


def ticket(address):
    return {"fields": {"Address": address}, "closed": False, "name": "P2-UI-x"}


class PerfBadge(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        tp.DATA = pathlib.Path(self.dir.name) / "lighthouse.json"
        tp._cache.update(mtime=None, data=None)
        tp.DATA.write_text(json.dumps({"measured": "2026-12-07", "pages": {
            "home": {"perf": 93}, "signin": {"perf": 61}, "mom": {"perf": 40}, "msdee": {"perf": 70},
            "todo": {"perf": None, "error": "timeout"}}}))

    def tearDown(self):
        self.dir.cleanup()

    def test_keys(self):
        self.assertEqual(tp.page_key("example.com > / (home)"), "home")
        self.assertEqual(tp.page_key("example.com > msdee (Mom) > /mom"), "mom")
        self.assertEqual(tp.page_key("example.com > msdee (Mom)"), "msdee")
        self.assertIsNone(tp.page_key("NUC > Docker and system upkeep"))
        self.assertIsNone(tp.page_key(""))

    def test_badges(self):
        self.assertEqual(tp.badge(ticket("example.com > / (home)")), "🚀🟢93")
        self.assertEqual(tp.badge(ticket("example.com > sign-in (auth) > /admin/people")), "🚀🟠61")
        self.assertEqual(tp.badge(ticket("example.com > msdee (Mom) > /mom")), "🚀🔴40")

    def test_unmeasured_is_empty(self):
        self.assertEqual(tp.badge(ticket("example.com > todo (tickets)")), "")   # run failed: no number
        self.assertEqual(tp.badge(ticket("Backups > kopia")), "")
        tp.DATA.unlink()
        tp._cache.update(mtime=None, data=None)
        self.assertEqual(tp.badge(ticket("example.com > / (home)")), "")


if __name__ == "__main__":
    unittest.main()
