"""finish_pass_rotation_pc.py - finish the LiteLLM master key and PC SERVICE_KEY rotation AFTER Jason has put new
values in Proton Pass (2026-11-23). Never prints a key: lengths and 8-character fingerprints only.

    py -3.14 -I D:/scratchpad/nuc/keys/finish_pass_rotation_pc.py

Why Jason does step 0: on the PC these keys are NOT in .env. It holds pass:// references ("API keys/ai-stack
LITELLM_MASTER_KEY", "API keys/ai-stack SERVICE_KEY"), and ai-compose.cmd runs `pass-cli run --env-file .env`,
so the live values come from Proton Pass. pass-cli can only update a field with the value on the command line,
and the pass-cli-safety rule is "secrets via stdin only". So the value is made in the Pass app instead:
  0. Jason, in the Proton Pass app: open each item, field as referenced in .env, Generate a new value.
     LITELLM_MASTER_KEY must start with "sk-" (type sk- then paste a generated 40+ character password).
Then this script:
  1. notes the fingerprints the running containers have now (old values) and which RUNNING services carry them;
  2. recreates exactly those services through ai-compose.cmd (so pass-cli injects the new values);
  3. checks LiteLLM: new master -> /v1/models 200, old -> refused; and that every recreated container's value
     changed;
  4. copies the new master to the NUC (it uses the same key: auth.nuc.env LITELLM_MASTER_KEY and .env LITELLM_KEY,
     both fingerprint d60f8272 on 11-23) over ssh STDIN, written in place, then recreates auth-nuc and intake and
     checks intake reaches LiteLLM (200).
If Pass still holds the old value (fingerprints unchanged) it stops before touching anything.
The NUC's own SERVICE_KEY was already rotated on 11-23 (rotate_env_secret.py); PC and NUC no longer share it,
which is fine: no PC service calls the NUC levels endpoint and no NUC service calls the PC one (checked 11-23).
Variables: AI (ai-stack folder), KEYS, before / after (service -> {key: fp}), master (new value, never printed).
"""
import hashlib
import json
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

AI = Path(r"C:\Jasons New Site\www\ai-stack")
KEYS = ("LITELLM_MASTER_KEY", "SERVICE_KEY", "ROUTER_API_KEY", "OPENAI_API_KEY", "KITCHEN_LLM_KEY")
NUC = "server@100.64.0.10"


def fp(v: str) -> str:
    return hashlib.sha256(v.encode()).hexdigest()[:8]


def env_of(container: str) -> dict:
    r = subprocess.run(["docker", "inspect", "-f", "{{json .Config.Env}}", container], capture_output=True, text=True)
    out = {}
    for line in json.loads(r.stdout or "[]"):
        k, _, v = line.partition("=")
        if k in KEYS and v:
            out[k] = v
    return out


def running() -> dict:
    """compose service -> container name, for running services of the ai-stack project."""
    r = subprocess.run(["docker", "ps", "--filter", "label=com.docker.compose.project.working_dir=" + str(AI),
                        "--format", "{{.Label \"com.docker.compose.service\"}} {{.Names}}"], capture_output=True, text=True)
    return dict(line.split(" ", 1) for line in r.stdout.splitlines() if " " in line)


def status(key: str) -> int:
    req = urllib.request.Request("http://127.0.0.1:4000/v1/models", headers={"Authorization": "Bearer " + key})
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            return r.status
    except urllib.error.HTTPError as e:
        return e.code
    except OSError:
        return 0


def main() -> int:
    svc = running()
    old_master = env_of(svc["litellm"]).get("LITELLM_MASTER_KEY", "")
    old_service = env_of(svc["auth"]).get("SERVICE_KEY", "")
    targets = sorted(s for s, c in svc.items() if any(v in (old_master, old_service) for v in env_of(c).values()))
    print(f"old master fp {fp(old_master)}, old PC service key fp {fp(old_service)}; recreate: {', '.join(targets)}")
    subprocess.run(["cmd", "/c", str(AI / "ai-compose.cmd"), "up", "-d", "--no-deps", "--force-recreate", *targets], cwd=AI,
                   capture_output=True, text=True)
    time.sleep(10)
    svc = running()
    master = env_of(svc["litellm"]).get("LITELLM_MASTER_KEY", "")
    service = env_of(svc["auth"]).get("SERVICE_KEY", "")
    print(f"new master fp {fp(master)} (len {len(master)}), new PC service key fp {fp(service)}")
    if master == old_master or service == old_service:
        print("Pass still gives the OLD value for at least one key (nothing else changed except a restart).")
        print("Generate the new values in the Proton Pass app first (see the header), then run this again.")
        return 1
    if not master.startswith("sk-"):
        print("the new master does not start with sk-: fix it in Pass and run again (LiteLLM refuses it otherwise)")
        return 1
    stale = [s for s in targets if s in svc and any(v in (old_master, old_service) for v in env_of(svc[s]).values())]
    for _ in range(40):
        if status(master) == 200:
            break
        time.sleep(3)
    ok = status(master) == 200 and status(old_master) in (400, 401, 403) and not stale
    print(f"LiteLLM: new 200 {status(master) == 200}, old refused {status(old_master) in (400, 401, 403)}, "
          f"containers still on an old value: {stale or 'none'}")
    if not ok:
        print("PC check FAILED: NUC not touched. Old values are in Pass's item history (restore there and rerun ai-compose up -d).")
        return 1
    r = subprocess.run(["ssh", NUC, "python3 ~/learning-src/write_litellm_master.py"], input=master,
                       capture_output=True, text=True)
    print("NUC:", (r.stdout or r.stderr).strip()[-200:])
    if r.returncode != 0:
        return 1
    subprocess.run(["ssh", NUC, "cd ~/nuc-homelab && docker compose up -d --force-recreate auth-nuc intake >/dev/null 2>&1; "
                    "sleep 25; docker inspect -f '{{.Name}} {{.State.Health.Status}}' auth-nuc intake; "
                    "docker exec intake python -c \"import os,httpx;print('intake -> litellm', httpx.get(os.environ['LLM_BASE']+'/v1/models',"
                    "headers={'Authorization':'Bearer '+os.environ['LITELLM_KEY']},timeout=10).status_code)\""])
    return 0


if __name__ == "__main__":
    sys.exit(main())
