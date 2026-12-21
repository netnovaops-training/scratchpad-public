"""Insert the SparkyFitness services before top-level volumes:, add its network, add pass:// refs to .env.
Backups first. Edits in place (open r+) so bind-mounted inodes stay valid. Re-run is a no-op."""
import pathlib
import shutil
import sys

H = pathlib.Path.home() / "nuc-homelab"
A = pathlib.Path.home() / "archive/2026-12-17"
A.mkdir(parents=True, exist_ok=True)
comp, env = H / "docker-compose.yml", H / ".env"
shutil.copy2(comp, A / "docker-compose.yml.before-sparky")
shutil.copy2(env, A / "env.before-sparky")
snip = pathlib.Path(sys.argv[1]).read_text()
t = comp.read_text()
if "sparkyfitness-db:" not in t:
    i = t.index("\nvolumes:\n")
    t = t[:i] + "\n" + snip.rstrip("\n") + "\n" + t[i:]
    t = t.rstrip("\n") + "\n  sparkyfitness-net:\n    name: sparkyfitness-net\n"
    with open(comp, "r+") as f:
        f.seek(0)
        f.write(t)
        f.truncate()
e = env.read_text()
refs = {"SPARKY_DB_PASSWORD": "SparkyFitness DB password",
        "SPARKY_APP_DB_PASSWORD": "SparkyFitness app DB password",
        "SPARKY_API_ENCRYPTION_KEY": "SparkyFitness API encryption key",
        "SPARKY_AUTH_SECRET": "SparkyFitness auth secret"}
add = "".join(f"{k}=pass://NUC services/{v}/password\n" for k, v in refs.items() if f"\n{k}=" not in "\n" + e)
if add:
    with open(env, "a") as f:
        f.write(("" if e.endswith("\n") else "\n") + "# SparkyFitness 2026-12-17\n" + add)
print("ok")
