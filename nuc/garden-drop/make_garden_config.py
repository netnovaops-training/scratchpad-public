#!/usr/bin/env python3
"""make_garden_config.py - write Robin's Garden Drop config from Jason's drop.toml, without printing any address.

    python3 make_garden_config.py SOURCE_DROP_TOML OUT_DIR

Writes OUT_DIR/drop.toml (600): [brand] Garden Drop / garden, ONLY the [[person]] whose id is "robin" (copied from
Jason's file, so his sign-in addresses are not retyped anywhere), and every library switched off (all his files go
to his own unsorted folder until Jason decides where Garden for All files belong). Writes OUT_DIR/garden-drop.env
(600) with a new random INTAKE_KEY and GARDEN_DROP_KEY (the same value: the container checks it, Caddy sends it),
only if that file does not exist yet. Prints counts only. Refuses if there is no person "robin".
Variables: src (Jason's parsed drop.toml), robin (Robin's person table), out (output folder), lines (the new toml).
"""
import os
import secrets
import sys
import tomllib
from pathlib import Path

src = tomllib.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
out = Path(sys.argv[2])
robin = next((p for p in src.get("person", []) if p.get("id") == "robin"), None)
if robin is None:
    raise SystemExit("no [[person]] with id robin in the source drop.toml")


def q(v):
    """TOML value: strings quoted (with escapes), lists of strings, booleans."""
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, list):
        return "[" + ", ".join(q(x) for x in v) + "]"
    return '"' + str(v).replace("\\", "\\\\").replace('"', '\\"') + '"'


lines = ["# Garden Drop for Robin (made by make_garden_config.py). Only Robin; every library off = all to his unsorted.",
         "[brand]", 'name = "Garden Drop"', 'short_name = "Garden Drop"', 'theme = "garden"', "",
         "[[person]]"]
for k in ("id", "name", "emails", "aliases", "private"):
    if k in robin:
        lines.append(f"{k} = {q(robin[k])}")
lines.append("")
for kind in ("document", "recipe", "workout", "book", "comic"):
    lines += [f"[library.{kind}]", "enabled = false", ""]
text = "\n".join(lines)
tomllib.loads(text)   # valid, or nothing is written
out.mkdir(parents=True, exist_ok=True)
os.chmod(out, 0o700)
cfg = out / "drop.toml"
cfg.write_text(text, encoding="utf-8")
os.chmod(cfg, 0o600)
env = out / "garden-drop.env"
if not env.exists():
    key = secrets.token_urlsafe(32)
    env.write_text(f"INTAKE_KEY={key}\nGARDEN_DROP_KEY={key}\n", encoding="utf-8")
    os.chmod(env, 0o600)
    made = "new key made"
else:
    made = "key kept"
print(f"garden config: 1 person (robin), {len(robin.get('emails', []))} sign-in address(es), 5 libraries off; {made}")
