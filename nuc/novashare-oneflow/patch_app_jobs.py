"""patch_app_jobs.py - T1075 step 2b: wire jobs_api into a COPY of intake/app.py (never the live file).

    python3 patch_app_jobs.py <path-to-copy-of-app.py>

Three exact-text edits; each anchor must appear exactly once or the script stops and changes nothing.
"""
import pathlib
import sys

p = pathlib.Path(sys.argv[1])
s = p.read_text(encoding="utf-8")
edits = [
    (
        "        return {**torrent.handle_file(tmp, name, email), \"size\": size}\n",
        "        out = {**torrent.handle_file(tmp, name, email), \"size\": size}\n"
        "        out[\"job\"] = jobs_api.start(email, who, out, name)   # T1075: progress for the one-flow page\n"
        "        return out\n",
    ),
    (
        "    res = _place_or_unsorted(tmp, name, digest, verdict, {\"uploader\": email, \"source\": \"drop\"})\n"
        "    return {**res, **verdict, \"size\": size}\n",
        "    res = _place_or_unsorted(tmp, name, digest, verdict, {\"uploader\": email, \"source\": \"drop\"})\n"
        "    out = {**res, **verdict, \"size\": size}\n"
        "    # T1075 (2026-11-28): one job per drop so the one-flow page can poll GET /status/<id>. start() never\n"
        "    # raises; the old page ignores the extra field. /upload, /share and the resumable finish all end here.\n"
        "    out[\"job\"] = jobs_api.start(email, who, out, name)\n"
        "    return out\n",
    ),
    (
        "from share import router as share_router\n",
        "import jobs_api  # noqa: E402  T1075: GET /status/<id> + start() used by route_file\n"
        "app.include_router(jobs_api.router)\n"
        "from share import router as share_router\n",
    ),
]
for old, new in edits:
    if s.count(old) != 1:
        sys.exit(f"anchor found {s.count(old)} times, nothing changed: {old[:60]!r}")
for old, new in edits:
    s = s.replace(old, new)
p.write_text(s, encoding="utf-8")
print("patched", p)
