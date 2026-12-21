"""test_github_merge.py - checks the T0870 group rule of github_merge.py without calling GitHub.

    python3 test_github_merge.py      (prints PASS/FAIL per case; exit 1 on any FAIL)
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import github_merge as gm  # noqa: E402

GREEN = [{"conclusion": "SUCCESS"}]
P22 = """Updates `rand` from 0.10.3 to 0.10.4
Updates `webauthn-rs` from 0.5.5 to 0.6.2
Updates `python` from `533b0b2` to `65a65fc`"""
CASES = [
    ("bump", ("1.2.3", "1.2.4"), "patch"), ("bump", ("1.2.3", "1.3.0"), "minor"), ("bump", ("1.2.3", "2.0.0"), "major"),
    ("bump", ("0.10.3", "0.10.4"), "patch"), ("bump", ("0.5.5", "0.6.2"), "major"), ("bump", ("0.0.1", "0.0.2"), "major"),
    ("bump", ("533b0b2", "65a65fc"), "digest"), ("bump", ("v2.1", "v2.2"), "minor"), ("bump", ("latest", "1.0"), "major"),
    ("pr", {"title": "Bump the all-dependencies group with 3 updates", "body": P22}, "group holds a major bump"),
    ("pr", {"title": "Bump the g group with 2 updates",
            "body": "Updates `rand` from 0.10.3 to 0.10.4\nUpdates `debian` from `62bd423` to `a72b443`"}, "MERGE"),
    ("pr", {"title": "Bump the g group with 1 update", "body": "Updates `node` from 22.1.0 to 22.2.0"}, "runtime"),
    ("pr", {"title": "Bump serde from 1.0.1 to 2.0.0", "body": ""}, "not a digest"),
]
fail = 0
for kind, arg, want in CASES:
    got = gm.bump(*arg) if kind == "bump" else gm.verdict({"statusCheckRollup": GREEN, **arg})
    ok = got == want if kind == "bump" else got.startswith(want) or want in got
    fail += not ok
    print(("PASS" if ok else "FAIL"), kind, (arg if kind == "bump" else arg["title"][:40]), "->", got)
sys.exit(1 if fail else 0)
