#!/usr/bin/env python3
"""patch_step2.py - wire ownerpasskey.py into a COPY of Abyss (sandbox dir given as argv[1]). 2026-12-05 autopilot.
Each replacement must match exactly once, else the script stops before writing anything."""
import pathlib
import sys

d = pathlib.Path(sys.argv[1])
EDITS = {
    "ownerpin.py": [
        ('    return {"set": True, "iter": ITER, "salt_v": rec["salt_v"], "salt_k": rec["salt_k"],\n'
         '            "locked_until": int(lu) if lu > time.time() else 0}',
         '    import ownerpasskey                    # late import: ownerpasskey imports this module\n'
         '    return {"set": True, "iter": ITER, "salt_v": rec["salt_v"], "salt_k": rec["salt_k"],\n'
         '            "locked_until": int(lu) if lu > time.time() else 0, "passkeys": ownerpasskey.public_list(rec)}'),
        ('        rec.update(salt_v=j["salt_v"], salt_k=j["salt_k"], verifier=j["verifier"], s=j["s"], set_at=int(time.time()))\n',
         '        rec.update(salt_v=j["salt_v"], salt_k=j["salt_k"], verifier=j["verifier"], s=j["s"], set_at=int(time.time()))\n'
         '        # P2-SEC-abyss-passkey-re-check-step-up (2026-12-05): each passkey wraps the OLD Pk, dead after a change.\n'
         '        # Dropped here in the same locked write; test_ownerpasskey.py "PIN change dropped passkeys" proves it.\n'
         '        rec.pop("passkeys", None)\n'),
    ],
    "app.py": [
        ("app.include_router(ownerpin.router)\n",
         "app.include_router(ownerpin.router)\n"
         "import ownerpasskey             # noqa: E402  (passkey unlock for the owner PIN, 2026-12-05; ownerpasskey.py)\n"
         "app.include_router(ownerpasskey.router)\n"),
    ],
    "Dockerfile": [
        ("managed.py ownerpin.py pieces.py /app/", "managed.py ownerpin.py ownerpasskey.py pieces.py /app/"),
        ("test_ownerpin.py test_noend.py", "test_ownerpin.py test_ownerpasskey.py test_noend.py"),
    ],
    "requirements.txt": [
        ("websockets==15.0.1\n",
         "websockets==15.0.1\n"
         "# Owner passkey unlock (P2-SEC-abyss-passkey-re-check-step-up, 2026-12-05): py_webauthn 3.0.1 (Duo Labs) checks\n"
         "# assertions. Its dependencies pinned to what pip resolved on python:3.12-slim that day; cryptography held at\n"
         "# 50.0.2 to match requirements-test.txt (webauthn needs >=49). Scan the image (Trivy) before going live.\n"
         "webauthn==3.0.1\ncryptography==50.0.2\ncbor2==6.3.0\npyOpenSSL==26.5.1\npyasn1==0.6.5\npyasn1_modules==0.4.2\n"
         "cffi==2.1.1\npycparser==3.12\n"),
    ],
}
new = {}
for name, pairs in EDITS.items():
    t = (d / name).read_text()
    for old, rep in pairs:
        if t.count(old) != 1:
            sys.exit("%s: %d matches for %r" % (name, t.count(old), old[:60]))
        t = t.replace(old, rep)
    new[name] = t
for name, t in new.items():
    (d / name).write_text(t)
print("patched", ", ".join(new))
