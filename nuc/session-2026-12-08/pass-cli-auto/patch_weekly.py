"""Add a pass-cli section to weekly_updates.py (2026-12-08, P3-OPS-automate-pass-cli-updates-nuc-pi).
Line-based edits with assertions; writes nothing unless every anchor is found exactly once."""
import sys

p = sys.argv[1]
lines = open(p).read().split("\n")

HELPER = r'''

def pass_cli_status() -> list[str]:
    """pass-cli lines for the email (2026-12-08): pinned vs installed per machine vs newest GitHub release.
    Returns [] when every machine runs the pin and no newer release exists. Report only: installing happens
    nightly from ~/nuc-homelab/pass-cli.pin (pass_cli_nightly.sh, PC task "pass-cli update")."""
    pin_file = Path.home() / "nuc-homelab" / "pass-cli.pin"
    m = re.search(r"(?m)^version=(\S+)", pin_file.read_text()) if pin_file.exists() else None
    pin = m.group(1) if m else "?"

    def ver(cmd: list[str]) -> str:
        try:
            out = subprocess.run(cmd, capture_output=True, text=True, timeout=30).stdout.split()
            return out[3] if len(out) > 3 else "?"
        except Exception:
            return "?"

    have = {"NUC": ver([str(Path.home() / ".local/bin/pass-cli"), "--version"]),
            "Pi 5": ver(["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=15", "-p", "1143",
                         "jason@100.64.0.11", "/home/user/.local/bin/pass-cli --version"])}
    pc = Path.home() / "nuc-homelab" / "audit" / "pc-pass-cli.txt"
    pcm = re.search(r"(?:NOOP pc: |-> )(\S+)", pc.read_text()) if pc.exists() else None
    have["PC"] = pcm.group(1) if pcm else "?"
    latest = "?"
    try:
        req = urllib.request.Request("https://api.github.com/repos/protonpass/pass-cli/releases/latest",
                                     headers={"User-Agent": "homelab-weekly-updates"})
        latest = json.loads(urllib.request.urlopen(req, timeout=20).read())["tag_name"]
    except Exception:
        pass
    out = []
    if latest not in ("?", pin):
        out.append(f"  - newer release {latest} (pin {pin}): to upgrade, edit ~/nuc-homelab/pass-cli.pin "
                   f"(version + 3 sha256 from github.com/protonpass/pass-cli/releases/tag/{latest})")
    out += [f"  - {k}: {v} (pin {pin})" for k, v in have.items() if v != pin]
    return (["pass-cli:"] + out) if out else []
'''.split("\n")


def find(prefix):
    hits = [i for i, l in enumerate(lines) if l.startswith(prefix)]
    assert len(hits) == 1, (prefix, hits)
    return hits[0]


i = find("def main(dry: bool, force: bool) -> None:")
lines[i:i] = HELPER[1:] + [""]

i = find("    if not stale:")
assert "no updates;" in lines[i + 1]
lines[i:i + 1] = ["    pcli = pass_cli_status()", "    if not stale and not pcli:"]

i = find('    text = "Containers with a newer image:')
expr = lines[i].split("=", 1)[1].strip()
head, sep, tail = expr.partition(" + foot")
assert sep, expr
lines[i:i + 1] = [
    "    text = ((" + head + ") if lines else \"\") \\",
    "        + (\"\\n\".join(pcli) + \"\\n\\n\" if pcli else \"\") + foot" + tail,
]

i = find('    msg["Subject"] = f"Container updates needed: {len(stale)}"')
lines[i] = '    msg["Subject"] = f"Container updates needed: {len(stale)}" + (" + pass-cli" if pcli else "")'

src = "\n".join(lines)
for imp in ("import json", "import urllib.request", "from pathlib import Path"):
    if imp not in src:
        src = src.replace("import hashlib\n", "import hashlib\n" + imp + "\n", 1)
open(p, "w").write(src)
print("patched")
