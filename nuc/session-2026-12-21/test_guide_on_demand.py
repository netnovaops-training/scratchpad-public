#!/usr/bin/env python3
"""Branch test for guide_on_demand.py (2026-12-21): stale guide + activity -> refresh chain runs; stale guide + no
activity -> idle, nothing runs. Uses the real API for nothing but the activity count in case 1; the refresh commands
and the state file are stubbed, so the real guide is untouched. Run with the API key in env (pass run)."""
import datetime as dt, importlib.util, pathlib, sys, tempfile

spec = importlib.util.spec_from_file_location("g", pathlib.Path.home() / "nuc-homelab/livetv/guide_on_demand.py")
g = importlib.util.module_from_spec(spec); spec.loader.exec_module(g)
g.STATE = pathlib.Path(tempfile.mkdtemp()) / "state.json"
ran = []
g.subprocess.run = lambda cmd, **k: (ran.append(pathlib.Path(cmd[-1]).name), type("R", (), {"returncode": 0})())[1]
g.last_refresh = lambda: dt.datetime.now(dt.timezone.utc) - dt.timedelta(hours=30)

print("real activity in 24 h:", g.real_activity(dt.datetime.now(dt.timezone.utc) - dt.timedelta(hours=24)))
g.main(); print("case active -> ran:", ran, "| state:", g.STATE.read_text())
ran.clear(); g.STATE.unlink()
g.real_activity = lambda since: 0
g.main(); print("case idle   -> ran:", ran, "| state:", g.STATE.read_text())
g.main(); print("case idle again (no second log line expected) -> ran:", ran)
