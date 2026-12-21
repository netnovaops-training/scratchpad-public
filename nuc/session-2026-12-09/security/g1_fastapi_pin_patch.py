"""G1 security fix (2026-12-13): find/ and study/ Dockerfiles pin fastapi==0.115.*, which
pulls starlette 0.46.2 (CVE-2026-48710, CISA KEV, fixed in starlette 1.0.1). Raise the pin to
fastapi==0.168.* (requires starlette>=1.6). Idempotent.
Run on the NUC: python3 g1_fastapi_pin_patch.py ~/nuc-homelab/find/Dockerfile ~/nuc-homelab/study/Dockerfile
"""
import sys

OLD = "        fastapi==0.115.* \\\n"
NEW = ("        # 2026-12-13 G1: 0.115 -> 0.168 so starlette >= 1.6 (CVE-2026-48710, KEV)\n"
       "        fastapi==0.168.* \\\n")
for path in sys.argv[1:]:
    text = open(path).read()
    if "fastapi==0.168.*" in text:
        print(path, "already patched")
    elif text.count(OLD) == 1:
        open(path, "w", newline="\n").write(text.replace(OLD, NEW))
        print(path, "patched")
    else:
        print(path, "pin not found exactly once; not changed")
