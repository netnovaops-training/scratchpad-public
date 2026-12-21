#!/usr/bin/env python3
"""studio-mcp - documents, PDFs and images for Claude Code and Hermes (T1154, 2026-12-01). Runs on the Pi 5.

Jason 12-01: "a MCP for the pi that can write documents and PDFs ... when I need an image ... cheap per api",
"use a paid API for the pi", "set spending cap to 1 dollar". Blueprint: D:/scratchpad/nuc/session-2026-11-30/
t1154/blueprint.md (REVISION section), image path through the NUC LiteLLM gateway (T1156).

Transport: stdio only (ssh -T -p 1143 jason@100.64.0.11 ~/bin/studio-mcp-stdio). No port is opened.
Tools:
  make_image(prompt, size, quality, variant)  paid image through the gateway (model "image"), $1/day cap (New York day)
  md_to_pdf(markdown, title)                  Markdown -> HTML (pandoc) -> PDF with the Pi's Gotenberg (127.0.0.1:3005)
  md_to_docx(markdown, title)                 Markdown -> Word with pandoc 3.14
  usage()                                     today's calls, spend, cap, what is left
  list_outputs(date, kind, limit)             finished files
Images go into documents as ![alt](gen:<id>) using the id make_image returned. Nothing else is fetched: every other
image (https, file paths, reference-style) and every raw HTML/LaTeX block is removed on pandoc's document tree (no
SSRF, no local file reads); the tool result lists what was removed.
Rules kept in code: the server picks every output name (out/<YYYY-MM-DD>/<id>.<ext>); same input -> same id -> the
existing file comes back with cached=true and no spend; image calls run one at a time under the spend lock, so the
cap cannot be raced; temp file + rename, so no half files; one JSONL log line per call (no key, prompt cut to 200).
Two caps: this server's ledger ($1/day) and the gateway key's own $1/day budget (LiteLLM). Either one stops spending.
OUTCOME: see T1154 Review in TODO-ALL.md (NUC).
"""
import base64
import datetime as dt
import fcntl
import hashlib
import json
import os
import pathlib
import re
import subprocess
import tempfile
import time
import urllib.error
import urllib.request
import uuid
from zoneinfo import ZoneInfo

from mcp.server.fastmcp import FastMCP

HOME = pathlib.Path(__file__).resolve().parent
OUT, LOG_DIR = HOME / "out", HOME / "log"
LOG = LOG_DIR / "calls.jsonl"
PANDOC = HOME / "bin" / "pandoc"
GATEWAY = os.environ.get("STUDIO_GATEWAY", "http://100.64.0.10:8553")
GOTENBERG = os.environ.get("STUDIO_GOTENBERG", "http://127.0.0.1:3005")
KEY = os.environ.get("STUDIO_KEY", "").strip()
CAP_USD = float(os.environ.get("STUDIO_DAILY_CAP_USD", "1.0"))
# Worst case for one image before the real cost is known (the gateway's x-litellm-response-cost header). Per quality,
# so a "high" image cannot slip one big image past the cap (12-01 self-review). low measured $0.0022 on 12-01.
RESERVE_USD = {"low": 0.02, "medium": 0.08, "high": 0.30}
TZ = ZoneInfo("America/New_York")
MAX_MD, MAX_PROMPT = 2_000_000, 4_000
SIZES = {"1024x1024", "1024x1536", "1536x1024"}
# Part of every document id: bump it when rendering changes, so old cached files are not handed back.
# 2 = 12-01 pandoc-tree sanitizer (v1 docx lost its images under --sandbox). 3 = style= attributes stripped.
RENDER_VERSION = 3
QUALITIES = {"low", "medium", "high"}
ID_RE = re.compile(r"^[0-9a-f]{24}$")
STYLE_ATTR = re.compile(r"\s(?:style|srcset|background|poster|data-src)\s*=\s*(\"[^\"]*\"|'[^']*'|[^\s>]+)", re.I)

mcp = FastMCP("studio")


class StudioError(Exception):
    """An error with a short class name the caller can act on (cap_reached, render_failed, ...)."""

    def __init__(self, kind, detail=""):
        super().__init__(f"{kind}: {detail}" if detail else kind)
        self.kind = kind


def today():
    """The spending day (New York), as YYYY-MM-DD."""
    return dt.datetime.now(TZ).strftime("%Y-%m-%d")


def scrub(text):
    """Cut an upstream message to 300 chars and remove the key if it ever appears."""
    text = str(text)[:300]
    return text.replace(KEY, "[key]") if KEY else text


def log(tool, status, ms, job_id="", nbytes=0, cost=0.0, error="", note=""):
    """Append one JSONL line (one write call, O_APPEND) - never a key, prompts cut to 200 chars."""
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    line = json.dumps({"ts": dt.datetime.now(TZ).isoformat(timespec="seconds"), "day": today(), "tool": tool,
                       "status": status, "ms": ms, "id": job_id, "bytes": nbytes, "cost": round(cost, 6),
                       "error": error, "note": note[:200]}) + "\n"
    fd = os.open(LOG, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
    try:
        os.write(fd, line.encode())
    finally:
        os.close(fd)


def spent_today():
    """Sum of cost on today's log lines."""
    if not LOG.exists():
        return 0.0
    day, total = today(), 0.0
    with open(LOG, encoding="utf-8") as f:
        for ln in f:
            try:
                rec = json.loads(ln)
            except ValueError:
                continue
            if rec.get("day") == day:
                total += float(rec.get("cost") or 0)
    return total


def job_id(tool, *parts):
    """24-hex content id: same tool + same input + same options -> same id."""
    h = hashlib.sha256(tool.encode())
    for p in parts:
        h.update(b"\0" + str(p).encode())
    return h.hexdigest()[:24]


def find_output(jid, ext):
    """An existing finished file for this id (any day), or None."""
    hits = sorted(OUT.glob(f"*/{jid}.{ext}"))
    return hits[-1] if hits else None


def write_output(jid, ext, data):
    """Write bytes to out/<today>/<id>.<ext> through a temp file + rename; returns the path."""
    day_dir = OUT / today()
    day_dir.mkdir(parents=True, exist_ok=True)
    final = (day_dir / f"{jid}.{ext}").resolve()
    if not final.is_relative_to(OUT.resolve()):
        raise StudioError("bad_path")
    st = os.statvfs(day_dir)
    if st.f_bavail * st.f_frsize < 500_000_000 + len(data):
        raise StudioError("disk_full", "less than 500 MB free on the Pi")
    tmp = day_dir / f".{jid}.{uuid.uuid4().hex[:8]}.tmp"
    with open(tmp, "wb") as f:
        f.write(data)
    os.replace(tmp, final)
    return final


class Lock:
    """Exclusive flock on log/<name>.lock (released by the kernel even if the process dies)."""

    def __init__(self, name):
        LOG_DIR.mkdir(parents=True, exist_ok=True)
        self.path = LOG_DIR / f"{name}.lock"

    def __enter__(self):
        self.f = open(self.path, "w")
        fcntl.flock(self.f, fcntl.LOCK_EX)
        return self

    def __exit__(self, *exc):
        fcntl.flock(self.f, fcntl.LOCK_UN)
        self.f.close()


def pandoc(args, data, timeout=60):
    """Run the pinned pandoc with stdin data; returns stdout bytes or raises render_failed/timeout."""
    try:
        p = subprocess.run([str(PANDOC), *args], input=data, capture_output=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        raise StudioError("timeout", f"pandoc over {timeout} s")
    if p.returncode != 0:
        raise StudioError("render_failed", scrub(p.stderr.decode(errors="replace")[-2000:]))
    return p.stdout


def sanitize(markdown):
    """Parse the Markdown with pandoc (raw HTML off) and walk the document tree: every image whose target is not an
    existing gen:<id> becomes its alt text, every raw HTML/LaTeX block or inline is dropped. Working on the tree (not
    a regex) also catches reference-style images ([x]: /etc/passwd) and autolinks. 12-01 test: the first regex version
    missed reference-style images, and pandoc --sandbox also blocked our own images (docx came out 10 KB).
    Returns (pandoc JSON bytes, {filename: path}, [removed targets])."""
    files, removed = {}, []
    doc = json.loads(pandoc(["--sandbox", "-f", "markdown-raw_html-raw_tex-raw_attribute", "-t", "json"],
                            markdown.encode()))

    def walk(node):
        if isinstance(node, list):
            out = []
            for item in node:
                if isinstance(item, dict) and item.get("t") in ("RawBlock", "RawInline"):
                    removed.append(f"raw {item['c'][0]} block")
                    continue
                out.append(walk(item))
            return out
        if isinstance(node, dict):
            if node.get("t") == "Image":
                attr, alt, (target, tit) = node["c"]
                if target.startswith("gen:") and ID_RE.match(target[4:]) and find_output(target[4:], "png"):
                    files[f"{target[4:]}.png"] = find_output(target[4:], "png")
                    return {"t": "Image", "c": [attr, walk(alt), [f"{target[4:]}.png", tit]]}
                removed.append(target[:80])
                return {"t": "Span", "c": [["", [], []], walk(alt) or [{"t": "Str", "c": "[image removed]"}]]}
            return {k: walk(v) for k, v in node.items()}
        return node

    doc["blocks"] = walk(doc["blocks"])
    doc["meta"] = walk(doc.get("meta", {}))
    return json.dumps(doc).encode(), files, removed


def check_markdown(markdown):
    """Reject empty or oversize Markdown before any work."""
    if not markdown or not markdown.strip():
        raise StudioError("empty_input")
    if len(markdown.encode()) > MAX_MD:
        raise StudioError("input_too_large", f"Markdown over {MAX_MD} bytes")


def multipart(fields):
    """Build a multipart/form-data body from [(name, filename, bytes)]; returns (body, content type)."""
    boundary = uuid.uuid4().hex
    out = bytearray()
    for name, filename, data in fields:
        out += (f"--{boundary}\r\nContent-Disposition: form-data; name=\"{name}\"; filename=\"{filename}\"\r\n"
                f"Content-Type: application/octet-stream\r\n\r\n").encode() + data + b"\r\n"
    out += f"--{boundary}--\r\n".encode()
    return bytes(out), f"multipart/form-data; boundary={boundary}"


PAGE = ('<!doctype html><html><head><meta charset="utf-8"><title>@TITLE@</title><style>'
        'body{font-family:sans-serif;max-width:46em;margin:2em auto;line-height:1.5}img{max-width:100%}'
        'pre,code{background:#f4f4f4}table{border-collapse:collapse}td,th{border:1px solid #ccc;padding:4px}'
        '</style></head><body>@BODY@</body></html>')


@mcp.tool()
def md_to_pdf(markdown: str, title: str = "Document") -> dict:
    """Turn Markdown into a PDF on the Pi (Gotenberg/Chromium, offline, free). Put generated images in with
    ![alt](gen:<id>) using an id from make_image. Returns {id, path, bytes, cached, removed}."""
    t0 = time.time()
    try:
        check_markdown(markdown)
        title = re.sub(r"[<>&\"']", "", title)[:120] or "Document"
        jid = job_id("pdf", RENDER_VERSION, markdown, title)
        with Lock(f"id-{jid}"):
            hit = find_output(jid, "pdf")
            if hit:
                log("md_to_pdf", "ok", int((time.time() - t0) * 1000), jid, hit.stat().st_size, note="cached")
                return {"id": jid, "path": str(hit), "bytes": hit.stat().st_size, "cached": True, "removed": []}
            clean, files, removed = sanitize(markdown)
            html = pandoc(["--sandbox", "-f", "json", "-t", "html5"], clean).decode()
            # Pandoc attributes ({style="background:url(...)"}) survive as style=; drop them so the page can never
            # ask Chromium for anything (Gotenberg's allow-list file:///tmp/ is the second fence). 12-01 self-review.
            html = STYLE_ATTR.sub("", html)
            page = PAGE.replace("@TITLE@", title).replace("@BODY@", html)
            fields = [("files", "index.html", page.encode())]
            fields += [("files", name, p.read_bytes()) for name, p in files.items()]
            body, ctype = multipart(fields)
            req = urllib.request.Request(f"{GOTENBERG}/forms/chromium/convert/html", data=body,
                                         headers={"Content-Type": ctype})
            try:
                with urllib.request.urlopen(req, timeout=60) as r:
                    pdf = r.read()
            except urllib.error.HTTPError as e:
                raise StudioError("render_failed", scrub(e.read().decode(errors="replace")))
            except (urllib.error.URLError, TimeoutError) as e:
                raise StudioError("renderer_unavailable", type(e).__name__)
            path = write_output(jid, "pdf", pdf)
        log("md_to_pdf", "ok", int((time.time() - t0) * 1000), jid, len(pdf))
        return {"id": jid, "path": str(path), "bytes": len(pdf), "cached": False, "removed": removed}
    except StudioError as e:
        log("md_to_pdf", "error", int((time.time() - t0) * 1000), error=e.kind)
        raise


@mcp.tool()
def md_to_docx(markdown: str, title: str = "Document") -> dict:
    """Turn Markdown into a Word .docx on the Pi (pandoc, offline, free). Images: ![alt](gen:<id>).
    Returns {id, path, bytes, cached, removed}."""
    t0 = time.time()
    try:
        check_markdown(markdown)
        title = title[:120] or "Document"
        jid = job_id("docx", RENDER_VERSION, markdown, title)
        with Lock(f"id-{jid}"):
            hit = find_output(jid, "docx")
            if hit:
                log("md_to_docx", "ok", int((time.time() - t0) * 1000), jid, hit.stat().st_size, note="cached")
                return {"id": jid, "path": str(hit), "bytes": hit.stat().st_size, "cached": True, "removed": []}
            clean, files, removed = sanitize(markdown)
            with tempfile.TemporaryDirectory(prefix="studio-") as work:
                w = pathlib.Path(work)
                # No --sandbox here: it also blocks our own images. Safe because sanitize() left only image
                # targets that are files we copied into this empty temp dir, and raw blocks are gone.
                for name, p in files.items():
                    (w / name).write_bytes(p.read_bytes())
                data = pandoc(["-f", "json", "-t", "docx", "--metadata", f"title={title}",
                               "--resource-path", work, "-o", "-"], clean)
            path = write_output(jid, "docx", data)
        log("md_to_docx", "ok", int((time.time() - t0) * 1000), jid, len(data))
        return {"id": jid, "path": str(path), "bytes": len(data), "cached": False, "removed": removed}
    except StudioError as e:
        log("md_to_docx", "error", int((time.time() - t0) * 1000), error=e.kind)
        raise


@mcp.tool()
def make_image(prompt: str, size: str = "1024x1024", quality: str = "low", variant: int = 0) -> dict:
    """Make one image with the paid API (about $0.002-0.04 each; $1/day cap). size: 1024x1024, 1024x1536 or
    1536x1024. quality: low, medium, high. Same prompt+options returns the same file free; change variant for a new
    one. Ask the user before spending. Returns {id, path, bytes, cost_usd, cached, spent_today, cap}."""
    t0 = time.time()
    try:
        if not prompt or not prompt.strip():
            raise StudioError("empty_input")
        if len(prompt) > MAX_PROMPT:
            raise StudioError("input_too_large", f"prompt over {MAX_PROMPT} chars")
        if size not in SIZES or quality not in QUALITIES:
            raise StudioError("bad_option", f"size one of {sorted(SIZES)}, quality one of {sorted(QUALITIES)}")
        if not KEY:
            raise StudioError("not_configured", "STUDIO_KEY missing (start through ~/bin/studio-mcp-stdio)")
        jid = job_id("image", prompt.strip(), size, quality, int(variant))
        with Lock("spend"):          # one image at a time: the cap check and the spend cannot race
            hit = find_output(jid, "png")
            if hit:
                log("make_image", "ok", int((time.time() - t0) * 1000), jid, hit.stat().st_size, note="cached")
                return {"id": jid, "path": str(hit), "bytes": hit.stat().st_size, "cost_usd": 0.0, "cached": True,
                        "spent_today": round(spent_today(), 4), "cap": CAP_USD}
            spent = spent_today()
            if spent + RESERVE_USD[quality] > CAP_USD:
                raise StudioError("cap_reached", f"spent ${spent:.3f} of ${CAP_USD:.2f} today (New York day)")
            body = json.dumps({"model": "image", "prompt": prompt, "n": 1, "size": size, "quality": quality}).encode()
            req = urllib.request.Request(f"{GATEWAY}/v1/images/generations", data=body, headers={
                "Authorization": f"Bearer {KEY}", "Content-Type": "application/json", "x-request-id": jid})
            try:
                with urllib.request.urlopen(req, timeout=120) as r:
                    res, cost = json.load(r), float(r.headers.get("x-litellm-response-cost") or RESERVE_USD[quality])
            except urllib.error.HTTPError as e:
                msg = scrub(e.read().decode(errors="replace"))
                kind = {429: "quota_exceeded", 400: "blocked_or_bad_request", 401: "auth_failed",
                        403: "not_allowed"}.get(e.code, f"http_{e.code}")
                if "budget" in msg.lower():
                    kind = "cap_reached"
                raise StudioError(kind, msg)
            except (urllib.error.URLError, TimeoutError) as e:
                raise StudioError("gateway_unavailable", type(e).__name__)
            item = (res.get("data") or [{}])[0]
            if not item.get("b64_json"):
                raise StudioError("empty_image", "the API returned no image")
            png = base64.b64decode(item["b64_json"])
            path = write_output(jid, "png", png)
            log("make_image", "ok", int((time.time() - t0) * 1000), jid, len(png), cost, note=prompt)
        return {"id": jid, "path": str(path), "bytes": len(png), "cost_usd": round(cost, 5), "cached": False,
                "spent_today": round(spent + cost, 4), "cap": CAP_USD}
    except StudioError as e:
        log("make_image", "error", int((time.time() - t0) * 1000), error=e.kind, note=prompt or "")
        raise


@mcp.tool()
def usage() -> dict:
    """Today's (New York day) calls per tool, errors, image spend, the cap and what is left."""
    day, by_tool, errors = today(), {}, {}
    if LOG.exists():
        for ln in open(LOG, encoding="utf-8"):
            try:
                rec = json.loads(ln)
            except ValueError:
                continue
            if rec.get("day") != day:
                continue
            by_tool[rec["tool"]] = by_tool.get(rec["tool"], 0) + 1
            if rec.get("status") != "ok":
                errors[rec.get("error") or "?"] = errors.get(rec.get("error") or "?", 0) + 1
    spent = spent_today()
    return {"day": day, "calls": by_tool, "errors": errors, "spent_usd": round(spent, 4), "cap_usd": CAP_USD,
            "left_usd": round(max(CAP_USD - spent, 0), 4)}


@mcp.tool()
def list_outputs(date: str = "", kind: str = "", limit: int = 50) -> list:
    """Finished files, newest first. date YYYY-MM-DD (empty = all), kind pdf|docx|png (empty = all)."""
    if date and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", date):
        raise StudioError("bad_option", "date is YYYY-MM-DD")
    if kind and kind not in {"pdf", "docx", "png"}:
        raise StudioError("bad_option", "kind is pdf, docx or png")
    files = [p for p in OUT.glob(f"{date or '*'}/*.{kind or '*'}") if not p.name.startswith(".")]
    files.sort(key=lambda p: p.stat().st_mtime, reverse=True)
    return [{"id": p.stem, "kind": p.suffix[1:], "path": str(p), "bytes": p.stat().st_size,
             "created": dt.datetime.fromtimestamp(p.stat().st_mtime, TZ).isoformat(timespec="seconds")}
            for p in files[:max(1, min(int(limit), 500))]]


def sweep_tmp():
    """Remove our own temp files older than 5 minutes left by a crash (names .<id>.<rand>.tmp only)."""
    cutoff = time.time() - 300
    for p in OUT.glob("*/.*.tmp"):
        if p.stat().st_mtime < cutoff:
            p.unlink(missing_ok=True)


if __name__ == "__main__":
    import sys
    if "--selfcheck" in sys.argv:
        ok = PANDOC.exists() and subprocess.run([str(PANDOC), "--version"], capture_output=True).returncode == 0
        try:
            urllib.request.urlopen(f"{GOTENBERG}/health", timeout=5)
            gb = True
        except Exception:
            gb = False
        print(json.dumps({"pandoc": ok, "gotenberg": gb, "STUDIO_KEY_set": bool(KEY), "cap": CAP_USD,
                          "gateway": GATEWAY, "spent_today": spent_today()}))
        sys.exit(0 if ok and gb and KEY else 1)
    OUT.mkdir(parents=True, exist_ok=True)
    sweep_tmp()
    mcp.run()
