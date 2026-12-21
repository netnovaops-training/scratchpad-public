"""serve_v2.py - run the PATCHED sandbox intake app for a browser test of /v2 (T1075 step 3). Sandbox only.

    docker run --rm --network host --user 1000:1000 -e TMPDIR=/tmp -v ~/sandbox/t1075/intake:/t:ro -w /t \
        --entrypoint python intake-t1075:test serve_v2.py

Listens on 127.0.0.1:18975 only (no open port: reached from the PC through an ssh -L tunnel). Caddy's gate is
stood in for by a middleware that sets X-Auth-Email to a fake test person, so nothing real is signed in.
All folders are under /tmp in the container (gone when it stops); the LLM, auth and Gotenberg URLs point at an
unroutable address, so a sent file ends "kept safe" (no model to classify it): that is the path this test wants
to see end to end, because it must never show a false "Filed".
"""
import os
import pathlib
import sys
import tempfile

T = pathlib.Path(tempfile.mkdtemp(prefix="v2serve-"))
(T / "drop.toml").write_text('[brand]\nname = "Novashare"\ntheme = "horizon"\n[[person]]\nid = "jason"\n'
                             'name = "Jason"\nemails = ["j@example.invalid"]\n')
os.environ.update(DROP_CONFIG=str(T / "drop.toml"), INTAKE_KEY="k-test", INTAKE_TOKEN="t-test",
                  INTAKE_ALLOWED_PEERS="127.0.0.1", INTAKE_EDGE_PEERS="127.0.0.1", INTAKE_SERVICE_PEERS="10.255.255.2",
                  INTAKE_JOBS=str(T / "jobs"), INTAKE_STAGE=str(T / "stage"), INTAKE_UNSORTED=str(T / "unsorted"),
                  INTAKE_LOG=str(T / "intake.log"), INTAKE_DEVICES_DB=str(T / "devices.db"),
                  INTAKE_RELAY_DIR=str(T / "relay"), INTAKE_ABYSS_ORIGIN="https://abyss.example.invalid",
                  INTAKE_QUARANTINE=str(T / "quarantine"), PENDING_ROOT=str(T / "pending"))
for k in ("LLM_BASE", "AUTH_LEVELS_URL", "GOTENBERG_URL"):
    os.environ.setdefault(k, "http://10.255.255.1")
sys.path.insert(0, "/t")

import uvicorn  # noqa: E402

import app  # noqa: E402


class Gate:
    """Stand-in for Caddy forward_auth: every request is the fake test person."""

    def __init__(self, inner):
        self.inner = inner

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http":
            hs = [(k, v) for k, v in scope["headers"] if k not in (b"x-auth-email", b"x-auth-level")]
            scope = {**scope, "headers": hs + [(b"x-auth-email", b"j@example.invalid"), (b"x-auth-level", b"full")]}
        await self.inner(scope, receive, send)


uvicorn.run(Gate(app.app), host="127.0.0.1", port=18975, log_level="warning")
