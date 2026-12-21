#!/usr/bin/env python3
"""Offline tests for home_v2.py (no network, no docker): run next to home_cards.py.
  python3 -m unittest test_home_v2 -v"""
import json
import re
import unittest
from pathlib import Path
from unittest import mock

import home_cards
import home_v2

OWNER = {"email": "owner@example.invalid", "name": "Pat Owner", "apps_unrestricted": True}
FAMILY = {"email": "kin@example.invalid", "name": "Kin", "apps": ["money"], "apps_unrestricted": False}
GUEST = {"email": "g1@invite.local", "name": "Visitor", "apps": [], "apps_unrestricted": False}
SNAP = {"at": 1, "alert": {"level": 0, "text": "All good."}, "uptime": [{"name": "Tandoor", "up": False, "day": 97.5}],
        "machines": [{"id": "nuc", "name": "NUC", "role": "server", "up": 1.0, "cpu": 20.0, "ram": 90.0, "temp": None,
                      "drives": [{"n": "System", "v": 40.0}]}]}

# Fans & temps: real-shaped readings (the shape hw_readings() returns; numbers like the 11-24 Prometheus values)
HWR = {"pc_up": True, "pi_fan": 1950, "pi_temp": 50, "fan_age": 20, "cpu_5m": 66, "pump_swing": 900, "gpu_starts": {"GPU Fan 1": 3}, "nas_ok": 1,
       "fans": {"System Fan #4 / Pump": 5273, "CPU Fan": 1667, "CPU Optional Fan": 1573, "System Fan #1": 0,
                "System Fan #2": 0, "System Fan #3": 0, "GPU Fan 1": 0, "GPU Fan 2": 0},
       "temps": {"cpu": 64, "gpu": 61},
       "parks": {"supernova|M:": {"24h": 8, "1h": 1}},
       "smart": [{"machine": "supernova", "drive": "C:", "kind": "nvme", "field": "temp_c", "value": 37},
                 {"machine": "supernova", "drive": "C:", "kind": "nvme", "field": "passed", "value": 1},
                 {"machine": "supernova", "drive": "M:", "kind": "hdd", "field": "temp_c", "value": 26},
                 {"machine": "nas", "drive": "Drive 1", "kind": "hdd", "field": "temp_c", "value": 40},
                 {"machine": "nas", "drive": "Drive 1", "kind": "hdd", "field": "reallocated", "value": 0}],
       "nas": [{"kind": "disk", "name": "Drive 1", "status": "normal"},
               {"kind": "pool", "name": "Storage Pool 1", "status": "normal"}]}


SHELF = {"people": {"pat": [{"title": "Own Book", "at": 5}]}, "shared": [{"title": "Shared Book", "at": 4}]}


def hw(**change):
    """A copy of HWR; dict values are merged into the matching dict, anything else replaces it."""
    r = json.loads(json.dumps(HWR))
    for k, v in change.items():
        r[k] = {**r[k], **v} if isinstance(v, dict) and isinstance(r.get(k), dict) else v
    return r


def row(rows, label):
    return next(i for i in rows if i["label"] == label)


def fake_can_use(p, app):
    return p is OWNER if app == "todo" else (p is OWNER or app in p.get("apps", []) or app == "")


class T(unittest.TestCase):
    def setUp(self):
        self.p = [mock.patch.object(home_cards, "can_use", side_effect=fake_can_use),
                  mock.patch.object(home_v2, "probe", side_effect=lambda s, k: ("ok", "Online, 1 ms") if s and s[0] != "kuma"
                                    else ("bad", "Down") if s else ("unknown", "x")),
                  mock.patch.object(home_v2, "weather", return_value=None),
                  mock.patch.object(home_v2, "todo_summary", return_value={"open": 3, "p1": 1, "first": [
                      {"label": "T1", "detail": "mail owner@example.invalid about it", "href": "/todo/#T1"}]}),
                  mock.patch.object(home_v2, "hw_readings", return_value=hw()),
                  # v2.1 sources: offline fakes
                  mock.patch.object(home_v2, "metrics_grants", return_value=set()),
                  mock.patch.object(home_v2, "owncast_live", return_value=True),
                  mock.patch.object(home_v2, "latency", return_value={"supernova": (0.5, 0.9), "pi": (25.0, 31.2),
                                                                      "nas": None}),
                  mock.patch.object(home_v2, "nova_people", return_value={OWNER["email"]: "pat", FAMILY["email"]: "kin"}),
                  mock.patch.object(home_v2, "nova_waiting", return_value={"pat": 2}),
                  mock.patch.object(home_v2, "NET5", Path("/nonexistent/net.json")),
                  # v2.2 sources: offline fakes
                  mock.patch.object(home_v2, "shelves", return_value=SHELF),
                  mock.patch.object(home_v2, "CONFIG", Path("/nonexistent/home_v2.json")),
                  mock.patch.object(home_v2, "SECRET_REFS", Path("/nonexistent/secrets.refs")),
                  mock.patch.object(home_v2, "DOCS", Path("/nonexistent/documents")),
                  mock.patch.object(home_v2, "SEED_IDS", Path("/nonexistent/seed_ids.json")),
                  mock.patch.dict("os.environ", {}, clear=False)]
        for x in self.p:
            x.start()
        home_v2._cache.clear()

    def tearDown(self):
        for x in self.p:
            x.stop()

    def docs(self):
        return home_v2.build_all(SNAP, people=[OWNER, FAMILY, GUEST], landing={})

    def test_no_email_anywhere(self):
        for d in self.docs().values():
            self.assertNotRegex(json.dumps(d), r"[\w.+-]+@[\w-]+\.[a-z]{2,}")

    def test_roles_and_themes(self):
        d = self.docs()
        self.assertEqual([d[e]["role"] for e in (OWNER["email"], FAMILY["email"], GUEST["email"])], ["owner", "family", "guest"])
        self.assertEqual(d[GUEST["email"]]["theme"], "harbor")

    def test_only_owner_sees_machines_todo_alert(self):
        d = self.docs()
        kinds = lambda e: {c["kind"] for c in d[e]["cards"]}  # noqa: E731
        self.assertTrue({"machine", "todo", "abyss"} <= kinds(OWNER["email"]))
        for e in (FAMILY["email"], GUEST["email"]):
            self.assertFalse({"machine", "todo", "abyss", "fans", "latency"} & kinds(e))
            self.assertNotIn("alert", d[e])
            self.assertFalse(d[e]["metrics"])
            self.assertNotIn("bps", d[e]["city"])
        self.assertIn("calendar", kinds(FAMILY["email"]))
        self.assertNotIn("calendar", kinds(GUEST["email"]))

    def test_metrics_zone_and_grants(self):
        d = self.docs()
        own = d[OWNER["email"]]
        self.assertTrue(own["metrics"])
        self.assertEqual(own["city"], {"live": True, "bps": None})
        zone = {c["kind"] for c in own["cards"] if c.get("zone") == "metrics"}
        self.assertTrue({"machine", "fans", "latency"} <= zone <= home_v2.METRIC_KINDS, zone)   # + "hardware" where published
        self.assertFalse(any(c.get("zone") for c in own["cards"] if c["kind"] in ("day", "todo", "abyss", "calendar")))
        with mock.patch.object(home_v2, "metrics_grants", return_value={FAMILY["email"], GUEST["email"]}):
            g = home_v2.build_all(SNAP, people=[OWNER, FAMILY, GUEST], landing={})
        fam = {c["kind"] for c in g[FAMILY["email"]]["cards"]}
        self.assertTrue({"machine", "fans", "latency"} <= fam)
        self.assertFalse({"todo", "abyss"} & fam)
        self.assertNotIn("alert", g[FAMILY["email"]])
        self.assertFalse(g[GUEST["email"]]["metrics"])          # an invite link is shared: never a guest
        self.assertFalse({"machine", "fans", "latency"} & {c["kind"] for c in g[GUEST["email"]]["cards"]})

    def test_bandwidth_rows_prefer_net5(self):
        nuc = home_v2.machine_cards(SNAP, 1, {"nuc": (964907.2, 111158.7)})[0]
        self.assertEqual([(i["label"], i["value"], i["unit"]) for i in nuc["items"][-2:]],
                         [("Download", 964907, "b/s"), ("Upload", 111159, "b/s")])
        nonet = home_v2.machine_cards(SNAP, 1, {})[0]          # nothing known: null, never a fake 0
        self.assertEqual([i["value"] for i in nonet["items"][-2:]], [None, None])

    def test_latency_card(self):
        c = home_v2.latency_card({"supernova": (0.5, 0.9), "pi": (25.0, 31.2), "nas": None}, 1)
        self.assertEqual([(i["label"], i["status"], i["value"]) for i in c["items"]],
                         [("SuperNova", "ok", 0.9), ("Pi", "warn", 31.2), ("NAS", "bad", None)])
        self.assertEqual((c["status"], c["zone"]), ("bad", "metrics"))
        self.assertEqual(home_v2.latency_card(None, 1)["status"], "unknown")

    def test_novashare_waiting_per_person(self):
        d = self.docs()
        nv = lambda e: next(c for c in d[e]["cards"] if c["kind"] == "novashare")["items"][0]  # noqa: E731
        self.assertEqual(nv(OWNER["email"])["value"], 2)
        self.assertEqual((nv(FAMILY["email"])["value"], nv(FAMILY["email"])["detail"]), (0, "Nothing to pick up"))
        with mock.patch.object(home_v2, "nova_waiting", return_value=None):
            home_v2._cache.clear()
            down = next(c for c in self.docs()[OWNER["email"]]["cards"] if c["kind"] == "novashare")["items"][0]
            self.assertEqual((down["value"], down["detail"]), (None, "The relay did not answer"))

    def test_contract_fields(self):
        for d in self.docs().values():
            for c in d["cards"]:
                self.assertTrue({"id", "kind", "title", "status", "accent", "items", "updated"} <= set(c), c["id"])
                self.assertIn(c["status"], {"ok", "warn", "bad", "unknown", "soon"})

    def test_missing_numbers_stay_null(self):
        nuc = next(c for c in self.docs()[OWNER["email"]]["cards"] if c["id"] == "machine-nuc")
        temp = next(i for i in nuc["items"] if i["label"] == "Temperature")
        self.assertIsNone(temp["value"])
        self.assertEqual(nuc["status"], "warn")   # memory 90 % is the worst known reading

    def test_kuma_down_reaches_the_app(self):
        # 12-08: no card uses a Kuma check now (Recipes moved to the PC door); give it one here to keep the test
        with mock.patch.dict(home_v2.CHECKS, {"/recipe/": ("kuma", "Tandoor")}):
            rec = next(c for c in self.docs()[OWNER["email"]]["cards"] if c["title"] == "Recipes")
        self.assertEqual(rec["status"], "bad")

    def test_order_day_first_apps_last(self):
        cards = self.docs()[OWNER["email"]]["cards"]
        self.assertEqual(cards[0]["kind"], "day")
        first_app = next(i for i, c in enumerate(cards) if c["kind"] == "app")
        self.assertTrue(all(c["kind"] == "app" for c in cards[first_app:]))

    def test_check_for_longest_prefix(self):
        self.assertEqual(home_v2.check_for("/library/x"), home_v2.CHECKS["/library/"])
        self.assertIsNone(home_v2.check_for("/nothing-here/"))



class NovaDb(unittest.TestCase):
    """The relay count on a real (temporary) SQLite file: ready + unexpired, per recipient person."""

    def test_nova_waiting_reads_ready_unexpired(self):
        import sqlite3
        import tempfile
        import time as _t
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / "devices.db"
            c = sqlite3.connect(db)
            c.executescript("CREATE TABLE transfer(id TEXT, sender_person TEXT, state TEXT, expires_at INTEGER);"
                            "CREATE TABLE wrap(transfer_id TEXT, device_id TEXT, person TEXT);")
            now = int(_t.time())
            c.executemany("INSERT INTO transfer VALUES (?,?,?,?)", [("a", "pat", "ready", now + 99), ("b", "pat", "ready", now - 1),
                          ("c", "kin", "uploading", now + 99), ("d", "kin", "ready", now + 99)])
            c.executemany("INSERT INTO wrap VALUES (?,?,?)", [("a", "d1", "kin"), ("a", "d2", "kin"), ("b", "d1", "kin"),
                          ("c", "d3", "pat"), ("d", "d3", "pat")])
            c.commit()
            c.close()
            with mock.patch.object(home_v2, "NOVA_DB", db):
                self.assertEqual(home_v2.nova_waiting(), {"kin": 1, "pat": 1})
            empty = Path(tmp) / "empty.db"
            sqlite3.connect(empty).close()
            with mock.patch.object(home_v2, "NOVA_DB", empty):
                self.assertEqual(home_v2.nova_waiting(), {})
            with mock.patch.object(home_v2, "NOVA_DB", Path(tmp) / "none.db"):
                self.assertIsNone(home_v2.nova_waiting())



class FansTemps(unittest.TestCase):
    """Fans & temps rows: colours come only from hw_watch.py's alert rules."""

    def test_thresholds_match_hw_watch(self):
        here = Path(__file__).resolve()
        cands = [Path.home() / "hwmon/hw_watch.py"] + [d / "tools/hwmon/hw_watch.py" for d in here.parents]
        src = next((f for f in cands if f.exists()), None)
        if src is None:
            self.skipTest("hw_watch.py not found")
        s, H = src.read_text(encoding="utf-8"), home_v2.HW
        for needle in (f"pump < {H['pump_slow']}", f"val(sw[0]) > {H['pump_swing']}",
                       f"fans[fan] < {H['cpu_fan_slow']} and cpu > {H['cpu_fan_hot']}",
                       f"fans[fan] == 0 and gpu > {H['gpu_fan_hot']}", f"starts > {H['gpu_starts']}",
                       f"val(hot[0]) > {H['cpu_hot']}", f'limit = {H["hdd_hot"]} if m.get("kind") == "hdd" else {H["ssd_hot"]}',
                       f'(("24h", {H["parks_24h"]}), ("1h", {H["parks_1h"]}))', f"> {H['stale_s']}"):
            self.assertIn(needle, s)
        self.assertEqual(re.search(r'PUMP = "([^"]+)"', s).group(1), home_v2.PUMP_SENSOR)
        self.assertIn("COUNTERS = (" + ", ".join(f'"{c}"' for c in home_v2.SMART_BAD) + ")", s)

    def test_normal_readings_all_green_or_grey(self):
        rows = home_v2.hw_rows(hw())
        self.assertEqual([i["label"] for i in rows[:8]], ["Pump", "CPU fan", "CPU fan 2", "Case fan 1", "Case fan 2",
                                                          "Case fan 3", "GPU fan 1", "GPU fan 2"])
        self.assertEqual({i["status"] for i in rows}, {"ok", "off"})
        self.assertEqual(row(rows, "Pump")["value"], 5273)
        self.assertEqual(row(rows, "CPU")["unit"], "°C")
        for i in rows:   # colour is never the only signal
            self.assertTrue(i["word"])

    def test_pump(self):
        self.assertEqual(row(home_v2.hw_rows(hw(fans={"System Fan #4 / Pump": 2999})), "Pump")["status"], "bad")
        self.assertEqual(row(home_v2.hw_rows(hw(fans={"System Fan #4 / Pump": 3000})), "Pump")["status"], "ok")
        sw = row(home_v2.hw_rows(hw(pump_swing=2600)), "Pump")
        self.assertEqual((sw["status"], sw["word"]), ("warn", "swinging"))

    def test_zero_rpm(self):
        rows = home_v2.hw_rows(hw())
        self.assertEqual((row(rows, "Case fan 1")["status"], row(rows, "Case fan 1")["word"]), ("off", "not connected"))
        self.assertEqual((row(rows, "GPU fan 1")["status"], row(rows, "GPU fan 1")["word"]), ("ok", "resting"))
        cpu0 = row(home_v2.hw_rows(hw(fans={"CPU Fan": 0})), "CPU fan")   # an unexplained 0: amber, and it says so
        self.assertEqual((cpu0["status"], cpu0["word"], cpu0["value"]), ("warn", "no reading", 0))
        case = row(home_v2.hw_rows(hw(fans={"System Fan #2": 900})), "Case fan 2")   # a fan was plugged in
        self.assertEqual(case["status"], "ok")

    def test_meteor_only_for_failing_or_stopped_fans(self):
        rows = home_v2.hw_rows(hw())
        self.assertFalse(any(i.get("crash") for i in rows))      # not connected and GPU resting never crash
        self.assertTrue(row(home_v2.hw_rows(hw(fans={"CPU Fan": 0})), "CPU fan").get("crash"))
        self.assertTrue(row(home_v2.hw_rows(hw(fans={"System Fan #4 / Pump": 2999})), "Pump").get("crash"))
        self.assertTrue(row(home_v2.hw_rows(hw(temps={"gpu": 76})), "GPU fan 1").get("crash"))
        self.assertFalse(row(home_v2.hw_rows(hw(pump_swing=2600)), "Pump").get("crash"))   # swinging is not failing
        self.assertFalse(row(home_v2.hw_rows(hw(pc_up=False)), "Pump").get("crash"))

    def test_cpu_and_gpu_rules(self):
        hot_cpu = hw(fans={"CPU Fan": 700}, temps={"cpu": 71}, cpu_5m=71)
        self.assertEqual(row(home_v2.hw_rows(hot_cpu), "CPU fan")["status"], "bad")
        self.assertEqual(row(home_v2.hw_rows(hw(fans={"CPU Fan": 700}, temps={"cpu": 60})), "CPU fan")["status"], "ok")
        self.assertEqual(row(home_v2.hw_rows(hw(cpu_5m=91)), "CPU")["status"], "bad")
        self.assertEqual(row(home_v2.hw_rows(hw(cpu_5m=90, temps={"cpu": 90})), "CPU")["status"], "ok")
        hot = home_v2.hw_rows(hw(temps={"gpu": 76}))
        self.assertEqual((row(hot, "GPU fan 1")["status"], row(hot, "GPU")["status"]), ("bad", "bad"))
        self.assertEqual(row(home_v2.hw_rows(hw(gpu_starts={"GPU Fan 1": 31})), "GPU fan 1")["status"], "warn")

    def test_stale_and_pc_off(self):
        self.assertEqual(row(home_v2.hw_rows(hw(fan_age=601)), "Pump")["word"], "stale")
        off = row(home_v2.hw_rows(hw(pc_up=False)), "Pump")
        self.assertEqual((off["status"], off["value"]), ("unknown", None))

    def test_drive_temperature_limits(self):
        def st(kind, t):
            return home_v2.drive_rows([{"machine": "supernova", "drive": "X:", "kind": kind, "field": "temp_c",
                                        "value": t}], [], {})[0]["status"]
        self.assertEqual((st("hdd", 55), st("hdd", 56)), ("ok", "bad"))
        self.assertEqual((st("nvme", 56), st("nvme", 70), st("nvme", 71)), ("ok", "ok", "bad"))

    def test_drive_health_folded_in(self):
        smart = [{"machine": "nas", "drive": "Drive 3 (DX517-1)", "kind": "hdd", "field": f, "value": v}
                 for f, v in (("temp_c", 32), ("reallocated", 4954), ("pending", 32), ("passed", 1))]
        out = home_v2.drive_rows(smart, [{"kind": "disk", "name": "Drive 3 (DX517-1)", "status": "not_use"}], {})[0]
        self.assertEqual((out["label"], out["status"], out["word"]), ("DX517 drive 3", "warn", "out of use"))
        self.assertIn("4,954 reallocated", out["detail"])
        used = home_v2.drive_rows(smart, [{"kind": "disk", "name": "Drive 3 (DX517-1)", "status": "normal"}], {})[0]
        self.assertEqual((used["status"], used["word"]), ("bad", "errors"))
        failed = home_v2.drive_rows([{"machine": "nuc", "drive": "vault", "kind": "nvme", "field": "passed",
                                      "value": 0}], [], {})[0]
        self.assertEqual((failed["label"], failed["status"]), ("NUC vault", "bad"))
        parks = home_v2.drive_rows(smart[:1], [], {"nas|Drive 3 (DX517-1)": {"24h": 2001, "1h": 10}})[0]
        self.assertEqual((parks["status"], parks["word"]), ("warn", "head parking"))
        pool = home_v2.drive_rows([], [{"kind": "pool", "name": "Storage Pool 1", "status": "attention"},
                                       {"kind": "cache", "name": "SSD cache /volume1", "status": "attention (1/2 SSDs)"}], {})
        self.assertEqual([(p["label"], p["status"], p["word"]) for p in pool],
                         [("Pool 1", "bad", "attention"), ("SSD cache, volume 1", "bad", "attention")])

    def test_card_status_is_worst_row(self):
        self.assertEqual(home_v2.fans_card(hw(), 1)["status"], "ok")
        self.assertEqual(home_v2.fans_card(hw(pump_swing=2600), 1)["status"], "warn")
        c = home_v2.fans_card(hw(pump_swing=2600, fans={"CPU Fan": 0},
                                 nas=[{"kind": "pool", "name": "Storage Pool 1", "status": "attention"}]), 1)
        self.assertEqual(c["status"], "bad")
        self.assertTrue(c["line"].startswith("Pool 1: attention"))
        self.assertEqual(c["href"], "/grafana/d/hw-health/")
        down = home_v2.fans_card(None, 1)
        self.assertEqual((down["status"], down["items"]), ("unknown", []))

    def test_only_owner_gets_the_card(self):
        T.setUp(self)
        try:
            d = home_v2.build_all(SNAP, people=[OWNER, FAMILY, GUEST], landing={})
        finally:
            T.tearDown(self)
        self.assertIn("fans", {c["kind"] for c in d[OWNER["email"]]["cards"]})
        for e in (FAMILY["email"], GUEST["email"]):
            self.assertNotIn("fans", {c["kind"] for c in d[e]["cards"]})
        self.assertNotRegex(json.dumps(d[OWNER["email"]]), r"[\w.+-]+@[\w-]+\.[a-z]{2,}")


class PiFan(unittest.TestCase):
    # 2026-11-28: the Pi 5 fan + CPU temperature rows on the Fans & temps card.
    def test_states(self):
        st = lambda f, t: [(i["label"], i["status"], i["word"]) for i in home_v2.pi_rows(f, t)]
        self.assertEqual(st(1950, 50)[0], ("Pi 5 fan", "ok", "normal"))
        self.assertEqual(st(0, 45)[0], ("Pi 5 fan", "ok", "resting"))
        self.assertEqual(st(0, 70)[0], ("Pi 5 fan", "bad", "stopped"))
        self.assertTrue(home_v2.pi_rows(0, 70)[0].get("crash"))
        self.assertEqual(st(None, None), [("Pi 5 fan", "unknown", "no reading"), ("Pi 5 CPU", "unknown", "no reading")])
        self.assertEqual(st(3000, 82)[1], ("Pi 5 CPU", "bad", "too hot"))

    def test_not_marked_stale_by_the_pc_logger(self):
        r = {**HWR, "fan_age": 10_000}
        pi = [i for i in home_v2.hw_rows(r) if i["label"].startswith("Pi 5")]
        self.assertEqual({i["word"] for i in pi}, {"normal"})


if __name__ == "__main__":
    unittest.main()


class V22(unittest.TestCase):
    """v2.2: notes/profile, shelf, photos for all, context lines, per-person themes, page order in the file."""

    def setUp(self):
        import tempfile
        self.tmp = tempfile.TemporaryDirectory()
        t = Path(self.tmp.name)
        (t / "docs/pat/inbox/open").mkdir(parents=True)
        (t / "docs/pat/inbox/open/a.md").write_text('{"title": "Older", "updated": "2026-11-01T10:00:00"}\nbody stays unread\n')
        (t / "docs/pat/inbox/open/b.md").write_text('{"title": "Newer", "updated": "2026-11-20T10:00:00"}\nbody\n')
        (t / "docs/pat/prefs.json").write_text('{"goal": "", "interests": ["birds", " "], "hobbies": []}')
        (t / "docs/kin").mkdir()
        (t / "docs/kin/prefs.json").write_text('{"goal": "", "interests": [], "hobbies": []}')
        (t / "refs").write_text("# c\nPAPERLESS_API_TOKEN=pass://v/i/f\nOTHER pass://x\n".replace("\\n", "\n"))
        (t / "cfg.json").write_text(json.dumps({"themes": {OWNER["email"]: "aurora", FAMILY["email"]: "bogus"}}))
        self.p = [mock.patch.object(home_v2, "DOCS", t / "docs"), mock.patch.object(home_v2, "SECRET_REFS", t / "refs"),
                  mock.patch.object(home_v2, "CONFIG", t / "cfg.json"), mock.patch.object(home_v2, "SEED_IDS", t / "ids.json")]
        for x in self.p:
            x.start()
        home_v2._cache.clear()

    def tearDown(self):
        for x in self.p:
            x.stop()
        self.tmp.cleanup()

    def test_notes_and_profile(self):
        n = home_v2.notes_info("pat")
        self.assertEqual([x["title"] for x in n["notes"]], ["Newer", "Older"])
        self.assertEqual(n["profile"], [{"label": "Interests", "value": "birds"}])
        self.assertIsNone(home_v2.notes_info("kin"))          # filled nothing in: no card
        self.assertIsNone(home_v2.notes_info("nobody"))

    def test_page_slug(self):
        self.assertEqual(home_v2.page_slug("a@x.y", {"a@x.y": "/casey/"}), "casey")
        for bad in ("/../", "https://x/", "/a/b/", ""):
            self.assertIsNone(home_v2.page_slug("a@x.y", {"a@x.y": bad}))

    def test_newest_books_series_and_files(self):
        import os
        t = Path(self.tmp.name) / "lib"
        (t / "Series_One/vol").mkdir(parents=True)
        (t / "Series_One/vol/1.cbz").write_text("x")
        (t / "loose_book.pdf").write_text("x")
        (t / ".hidden").mkdir()
        (t / ".hidden/secret.pdf").write_text("x")
        (t / "notes.txt").write_text("x")
        os.utime(t / "loose_book.pdf", (100, 100))
        got = home_v2.newest_books([t])
        self.assertEqual([b["title"] for b in got], ["Series One", "loose book"])

    def test_context_needs_name_in_refs_and_env(self):
        with mock.patch.dict(home_v2.CONTEXT, {"Documents": ("PAPERLESS_API_TOKEN", lambda tok: f"len {len(tok)}"),
                                               "Media": ("JELLYFIN_API_KEY", lambda tok: "never")}, clear=True):
            with mock.patch.dict("os.environ", {"PAPERLESS_API_TOKEN": "abc", "JELLYFIN_API_KEY": "zzz"}):
                ctx = home_v2.app_context({"shared": [{"title": "B", "at": 1}]})
            self.assertEqual(ctx, {"Documents": "len 3", "Reader": "Newest: B"})   # Media: env set but not in refs
            self.assertEqual(home_v2.missing_tokens(), ["JELLYFIN_API_KEY"])

    def test_cards_order_themes_and_privacy(self):
        people = [OWNER, FAMILY, GUEST]
        landing = {OWNER["email"]: "/pat/", FAMILY["email"]: "/kin/"}
        with mock.patch.object(home_cards, "can_use", side_effect=lambda p, a: p is OWNER or a == ""), \
                mock.patch.object(home_v2, "probe", return_value=("ok", "Online, 1 ms")), \
                mock.patch.object(home_v2, "weather", return_value=None), \
                mock.patch.object(home_v2, "todo_summary", return_value={"open": 0, "p1": 0, "first": []}), \
                mock.patch.object(home_v2, "hw_readings", return_value=None), \
                mock.patch.object(home_v2, "metrics_grants", return_value=set()), \
                mock.patch.object(home_v2, "owncast_live", return_value=False), \
                mock.patch.object(home_v2, "latency", return_value=None), \
                mock.patch.object(home_v2, "nova_people", return_value={}), \
                mock.patch.object(home_v2, "nova_waiting", return_value={}), \
                mock.patch.object(home_v2, "NET5", Path("/nonexistent/net.json")), \
                mock.patch.object(home_v2, "shelves", return_value=SHELF):
            d = home_v2.build_all(SNAP, people=people, landing=landing)
        own, fam, gst = d[OWNER["email"]], d[FAMILY["email"]], d[GUEST["email"]]
        self.assertEqual((own["theme"], fam["theme"], gst["theme"]), ("aurora", "grove", "harbor"))   # bogus = default
        kinds = [c["kind"] for c in own["cards"]]
        self.assertEqual(kinds[:3], ["day", "notes", "shelf"])
        self.assertLess(kinds.index("photos"), kinds.index("machine"))
        shelf = next(c for c in own["cards"] if c["kind"] == "shelf")
        self.assertEqual((shelf["title"], shelf["items"][0]["label"]), ("Your shelf", "Own Book"))
        self.assertNotIn("shelf", [c["kind"] for c in fam["cards"]])          # no Reader grant: no shelf
        self.assertNotIn("notes", [c["kind"] for c in fam["cards"]])          # nothing filled in
        for doc in (fam, gst):
            self.assertIn("photos", [c["kind"] for c in doc["cards"]])
            self.assertFalse([c for c in doc["cards"] if c.get("zone") == "metrics"])
        day = own["cards"][0]
        self.assertEqual((day["endpoint"], day["home"]), ("wx", True))
        reader = next(c for c in own["cards"] if c.get("title") == "Reader")
        self.assertEqual(reader["ctx"], "Newest: Shared Book")
        for doc in d.values():
            self.assertNotRegex(json.dumps(doc), r"[\w.+-]+@[\w-]+\.[a-z]{2,}")


class Space(unittest.TestCase):
    """space layout (2026-11-24): per-person "layout" and a "seed" from HMAC(server key, random id), never the email."""

    def setUp(self):
        import tempfile
        self.tmp = tempfile.TemporaryDirectory()
        t = Path(self.tmp.name)
        self.ids = t / "seed_ids.json"
        (t / "cfg.json").write_text(json.dumps({"layouts": {OWNER["email"]: "space", FAMILY["email"]: "bogus"}}))
        self.p = [mock.patch.object(home_v2, "CONFIG", t / "cfg.json"), mock.patch.object(home_v2, "SEED_IDS", self.ids),
                  mock.patch.object(home_cards, "can_use", side_effect=fake_can_use),
                  mock.patch.object(home_v2, "probe", return_value=("ok", "Online, 1 ms")),
                  mock.patch.object(home_v2, "weather", return_value=None),
                  mock.patch.object(home_v2, "todo_summary", return_value={"open": 0, "p1": 0, "first": []}),
                  mock.patch.object(home_v2, "hw_readings", return_value=None),
                  mock.patch.object(home_v2, "metrics_grants", return_value=set()),
                  mock.patch.object(home_v2, "owncast_live", return_value=False),
                  mock.patch.object(home_v2, "latency", return_value=None),
                  mock.patch.object(home_v2, "nova_people", return_value={}),
                  mock.patch.object(home_v2, "nova_waiting", return_value={}),
                  mock.patch.object(home_v2, "NET5", Path("/nonexistent/net.json")),
                  mock.patch.object(home_v2, "shelves", return_value=SHELF),
                  mock.patch.object(home_v2, "SECRET_REFS", Path("/nonexistent/secrets.refs")),
                  mock.patch.object(home_v2, "DOCS", Path("/nonexistent/documents"))]
        for x in self.p:
            x.start()

    def tearDown(self):
        for x in self.p:
            x.stop()
        self.tmp.cleanup()

    def build(self, key):
        home_v2._cache.clear()
        env = {home_v2.SEED_KEY_ENV: key} if key else {}
        with mock.patch.dict("os.environ", env, clear=False):
            if not key:
                import os
                os.environ.pop(home_v2.SEED_KEY_ENV, None)
            return home_v2.build_all(SNAP, people=[OWNER, FAMILY, GUEST], landing={})

    def test_layouts(self):
        d = self.build("")
        self.assertEqual([d[p["email"]]["layout"] for p in (OWNER, FAMILY, GUEST)], ["space", "classic", "classic"])

    def test_no_key_no_seed_no_file(self):
        d = self.build("")
        self.assertFalse([x for x in d.values() if "seed" in x])
        self.assertFalse(self.ids.exists())

    def test_seed_stable_distinct_and_not_the_email(self):
        import hashlib
        import hmac
        import stat
        a = self.build("k" * 43)
        b = self.build("k" * 43)
        seeds = [a[p["email"]]["seed"] for p in (OWNER, FAMILY, GUEST)]
        self.assertEqual(seeds, [b[p["email"]]["seed"] for p in (OWNER, FAMILY, GUEST)])   # same every minute
        self.assertEqual(len(set(seeds)), 3)                                                  # nobody shares one
        for s in seeds:
            self.assertRegex(s, r"^[0-9a-f]{64}$")
        ids = json.loads(self.ids.read_text())
        self.assertEqual(seeds[0], hmac.new(b"k" * 43, ids[OWNER["email"]].encode(), hashlib.sha256).hexdigest())
        for p in (OWNER, FAMILY, GUEST):                     # the seed is not a hash of the email
            self.assertNotEqual(seeds[0], hmac.new(b"k" * 43, p["email"].encode(), hashlib.sha256).hexdigest())
        self.assertEqual(stat.S_IMODE(self.ids.stat().st_mode), 0o600)
        other = self.build("z" * 43)                         # another key: other systems, same ids
        self.assertNotEqual(other[OWNER["email"]]["seed"], seeds[0])
        self.assertEqual(json.loads(self.ids.read_text()), ids)
        for doc in a.values():
            self.assertNotRegex(json.dumps(doc), r"[\w.+-]+@[\w-]+\.[a-z]{2,}")

    def test_broken_ids_file_is_kept_and_no_seed(self):
        self.ids.write_text("{not json")
        d = self.build("k" * 43)
        self.assertFalse([x for x in d.values() if "seed" in x])
        self.assertEqual(self.ids.read_text(), "{not json")
