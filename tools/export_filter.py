"""List the files of a project tree that belong in the project-base export (no media, no secrets, no build junk).

Jason 2026-12-13 (ticket P1-BAK-export-whole-project-base-media-private): export the whole project base without
media to a PRIVATE GitHub snapshot and an encrypted Google Drive copy.
Usage: python3 export_filter.py ROOT [--docs]   -> NUL-separated paths relative to ROOT on stdout
  --docs  also list office documents (pdf/docx/pptx/xlsx/epub): those go to the encrypted Drive copy only,
          never to GitHub (they can hold personal details).
Runs the same on the PC, the NUC and the Pi (stdlib only), so every machine filters its own files before sending.
"""
import os
import re
import sys

SKIP_DIRS = {
    ".git", "node_modules", ".venv", "venv", "env", "__pycache__", "site-packages", "target", "dist", "build",
    ".next", ".cache", ".mypy_cache", ".pytest_cache", ".ruff_cache", ".tox", ".gradle", ".idea", ".vs",
    ".afk", ".claude", ".playwright-mcp", ".secrets", "secrets", "_local-data", "data", "volumes", "logs",
    "backups", "archive", "auth-data", "@eaDir", "#recycle", "$RECYCLE.BIN", "models", "media", "uploads", "photos",
}
MEDIA = re.compile(
    r"(?i)\.(mp3|flac|m4a|wav|aac|ogg|opus|wma|mp4|mkv|mov|avi|webm|m4v|jpg|jpeg|png|gif|webp|heic|avif|raw|cr2|"
    r"nef|arw|dng|psd|tif|tiff|bmp|ico|svgz|iso|img|zip|7z|rar|tar|gz|tgz|xz|zst|bz2|gguf|safetensors|bin|pt|pth|"
    r"onnx|ckpt|npy|npz|parquet|apk|aab|exe|msi|dll|so|dylib|o|a|lib|pyc|class|jar|war|whl|woff2?|ttf|otf|eot|"
    r"bundle|pack|idx|db|sqlite3?|db-wal|db-shm|kdbx|log|jsonl|pcap|vmdk|vhdx|qcow2)$")
DOCS = re.compile(r"(?i)\.(pdf|docx?|pptx?|xlsx?|odt|ods|odp|epub|azw3?|mobi|rtf)$")
SECRET = re.compile(
    r"(?i)(^\.git$|^\.gitmodules$|^\.env(\..*)?$|\.token$|\.key$|\.pem$|\.p12$|\.pfx$|\.crt$|^id_(rsa|ed25519|ecdsa)|\.kdbx$|"
    r"credentials.*\.json$|^\.netrc$|^\.pgpass$|^settings\.local\.json$|\.secret$|^known_hosts$|^authorized_keys$|"
    r"\.age$|\.gpg$|^rclone\.conf$|^config\.json$)")
KEEP_ENV = re.compile(r"(?i)^\.env\.(example|sample|template)$")
MAX = 5 * 1024 * 1024


def wanted(name, size, docs):
    if KEEP_ENV.match(name):
        return True
    if SECRET.search(name) or MEDIA.search(name) or size > MAX:
        return False
    if DOCS.search(name):
        return docs
    return True


def walk(root, docs):
    for d, dirs, files in os.walk(root, followlinks=True):
        dirs[:] = [x for x in dirs if x not in SKIP_DIRS and not x.endswith((".bak", "-backup", ".git"))]
        for f in files:
            p = os.path.join(d, f)
            try:
                st = os.stat(p)
            except OSError:
                continue
            if wanted(f, st.st_size, docs) and ".bak" not in f and ".before-" not in f:
                yield os.path.relpath(p, root)


if __name__ == "__main__":
    root, docs = sys.argv[1], "--docs" in sys.argv
    out = sys.stdout.buffer
    for rel in walk(root, docs):
        out.write(os.fsencode(rel) + b"\0")
