#!/usr/bin/env python3
"""Let the nightly Live TV test accept an empty guide on idle days. 2026-12-21.
The guide now refreshes only when someone used Jellyfin (livetv/guide_on_demand.py), so "guide empty for the next
6 h" on a day nobody used Jellyfin is expected. Run on the NUC: python3 patch_test_livetv_idle.py ~/learning-src/test_livetv.py
"""
import sys

p = sys.argv[1]
s = open(p).read()
old = '''            if p == 0:
                fails.append("guide empty for the next 6 h")'''
new = '''            if p == 0:
                # 2026-12-21: the guide refreshes only when someone used Jellyfin (livetv/guide_on_demand.py);
                # an empty guide on an idle day is expected, not a failure.
                st = pathlib.Path.home() / ".local/state/livetv-guide.json"
                idle = st.exists() and json.loads(st.read_text()).get("decision") == "idle"
                if not idle:
                    fails.append("guide empty for the next 6 h")'''
assert s.count(old) == 1, "check not found (already patched?)"
s = s.replace(old, new)
with open(p, "r+") as f:  # in place
    f.write(s)
    f.truncate()
print("patched", p)
