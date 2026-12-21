"""12-09 afk: test_home_v2.py had 3 stale tests (not code bugs):
- Case fan 1-3 rows were removed on purpose 12-09 (Jason: "remove these 3 fans"), tests still expected them.
- app_context gained the Tickets line + CARD_LINES on 12-08; the context test now isolates those.
Run on the NUC: python3 patch_stale_tests.py ~/learning-src/test_home_v2.py"""
import sys
from pathlib import Path

p = Path(sys.argv[1])
s = p.read_text(encoding="utf-8")
subs = [
    ('''        self.assertEqual([i["label"] for i in rows[:8]], ["Pump", "CPU fan", "CPU fan 2", "Case fan 1", "Case fan 2",
                                                          "Case fan 3", "GPU fan 1", "GPU fan 2"])''',
     '''        self.assertEqual([i["label"] for i in rows[:5]], ["Pump", "CPU fan", "CPU fan 2", "GPU fan 1", "GPU fan 2"])
        self.assertFalse([i for i in rows if i["label"].startswith("Case fan")])   # 12-09: unplugged case fans hidden'''),
    ('''        self.assertEqual((row(rows, "Case fan 1")["status"], row(rows, "Case fan 1")["word"]), ("off", "not connected"))''',
     '''        self.assertNotIn("Case fan 1", [i["label"] for i in rows])   # 12-09: nothing plugged in = no row'''),
    ('''                ctx = home_v2.app_context({"shared": [{"title": "B", "at": 1}]})''',
     '''                with mock.patch.object(home_v2, "tickets_today", return_value=None), \
                        mock.patch.object(home_v2, "CARD_LINES", []), mock.patch.dict(home_v2._cache, clear=True):
                    ctx = home_v2.app_context({"shared": [{"title": "B", "at": 1}]})'''),
    ('''        self.assertEqual({i["status"] for i in rows}, {"ok", "off"})''',
     '''        self.assertLessEqual({i["status"] for i in rows}, {"ok", "off"})   # "off" only came from the case fans'''),
]
for old, new in subs:
    assert s.count(old) == 1, old[:60]
    s = s.replace(old, new)
p.write_text(s, encoding="utf-8")
print("patched", p)
