"""Add the plugin env lines to the Pi's ~/stack/compose-music.yml navidrome service (2026-12-08). Idempotent."""
import sys
p = sys.argv[1]
s = open(p).read()
if "ND_PLUGINS_AUTORELOAD" in s:
    print("already there"); sys.exit(0)
anchor = "      - ND_LOGLEVEL=info\n"
assert s.count(anchor) == 1, "anchor"
add = ("      # 2026-12-08: plugin library. ~/bin/nd_plugins_sync.py (hourly) writes .ndp files listed in\n"
       "      # ~/stack/navidrome-plugins.txt into /data/plugins; AutoReload loads/unloads them, no restart.\n"
       "      - ND_PLUGINS_ENABLED=true\n"
       "      - ND_PLUGINS_AUTORELOAD=true\n")
open(p, "w").write(s.replace(anchor, anchor + add))
print("patched")
