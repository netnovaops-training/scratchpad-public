#!/usr/bin/env python3
"""release_record.py - write down exactly which image every running compose service uses.

Ticket P2-BAK-dev-home-production-paid-host-push, host-free part of Plan step 3
("deploy = tagged image ...; rollback = previous tag"). Written 2026-12-09 by the
to-do autopilot.

Why this exists: ~/nuc-homelab/docker-compose.yml names 36 images by :latest
(auto review 2026-12-09, finding 3). A :latest tag moves, so "roll back to the
previous one" has nothing to point at. This script records the immutable image
id (and the registry digest when the image came from a registry) of every running
container, so a known-good set is on file before any change and a future
production host can pull the same digests.

Read-only on Docker: it only runs `docker ps` and `docker inspect`. It writes one
JSON file to ~/nuc-homelab/releases/<YYYY-MM-DD_HHMM>-<project>.json and prints a
one-line summary. It never prints environment variables (they can hold secrets);
`docker inspect` output is parsed for the four fields below and nothing else.

Usage:
    release_record.py [--project nuc-homelab] [--out DIR] [--dry-run]
"""
import argparse
import json
import os
import subprocess
import sys
from datetime import datetime

DEFAULT_OUT = os.path.expanduser("~/nuc-homelab/releases")


def docker(*args: str) -> str:
    """Run a docker command and return stdout; exit with stderr on failure."""
    res = subprocess.run(["docker", *args], capture_output=True, text=True)
    if res.returncode != 0:
        sys.exit(f"docker {args[0]} failed: {res.stderr.strip()[:300]}")
    return res.stdout


def running_containers(project: str) -> list[str]:
    """Return ids of running containers labelled with this compose project."""
    out = docker("ps", "-q", "--filter", f"label=com.docker.compose.project={project}")
    return out.split()


def describe(container_ids: list[str]) -> list[dict]:
    """Return service, container name, image reference, image id and registry digests.

    Only these fields are read from `docker inspect`; Config.Env is never touched.
    Images built at home (for example nuc-homelab-abyss) have no registry digest:
    for those the image id (sha256 of the config) is the record, and checked
    2026-12-09: `docker image inspect` gives RepoDigests [] for them, while pulled
    images such as homebox give ["ghcr.io/...@sha256:..."].
    """
    if not container_ids:
        return []
    fmt = ('{{json (index .Config.Labels "com.docker.compose.service")}}\t{{json .Name}}'
           '\t{{json .Config.Image}}\t{{json .Image}}')
    rows = []
    image_ids = set()
    for line in docker("inspect", "--format", fmt, *container_ids).splitlines():
        service, name, ref, image_id = (json.loads(x) for x in line.split("\t"))
        rows.append({"service": service, "container": name.lstrip("/"),
                     "image": ref, "image_id": image_id})
        image_ids.add(image_id)
    # One `docker image inspect` per image, not one call for all: the first test
    # (2026-12-09 16:20) died with "No such image: sha256:ea04deab..." because
    # roomcam-view and roomcam-nas-sync run an image that was deleted after they
    # started (tag nuc-roomcam:2026-12-02). Those are kept and flagged
    # image_missing, since a container whose image is gone cannot be recreated
    # or rolled back to as it is - exactly what this record is meant to show.
    digests = {}
    for image_id in sorted(image_ids):
        res = subprocess.run(["docker", "image", "inspect", "--format",
                              "{{json .RepoDigests}}", image_id],
                             capture_output=True, text=True)
        digests[image_id] = json.loads(res.stdout) or [] if res.returncode == 0 else None
    for row in rows:
        found = digests.get(row["image_id"])
        row["image_missing"] = found is None
        row["repo_digests"] = found or []
    return sorted(rows, key=lambda r: (r["service"] or "", r["container"]))


def main() -> None:
    """Parse arguments, record the running set, write the file unless --dry-run."""
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--project", default="nuc-homelab")
    ap.add_argument("--out", default=DEFAULT_OUT)
    ap.add_argument("--dry-run", action="store_true", help="print the JSON, write nothing")
    a = ap.parse_args()

    rows = describe(running_containers(a.project))
    stamp = datetime.now().strftime("%Y-%m-%d_%H%M")
    record = {"project": a.project, "recorded": datetime.now().isoformat(timespec="seconds"),
              "host": os.uname().nodename, "services": rows}
    pulled = sum(1 for r in rows if r["repo_digests"])
    if a.dry_run:
        print(json.dumps(record, indent=1))
        return
    os.makedirs(a.out, exist_ok=True)
    path = os.path.join(a.out, f"{stamp}-{a.project}.json")
    if os.path.exists(path):
        sys.exit(f"{path} already exists; not overwriting")
    with open(path, "w") as fh:
        json.dump(record, fh, indent=1)
        fh.write("\n")
    missing = [r["container"] for r in rows if r["image_missing"]]
    print(f"{path}: {len(rows)} containers, {pulled} with a registry digest, "
          f"{len(rows) - pulled - len(missing)} home-built (image id only), "
          f"{len(missing)} image missing{': ' + ', '.join(missing) if missing else ''}")


if __name__ == "__main__":
    main()
