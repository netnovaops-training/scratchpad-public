"""T1067 part 2 (2026-11-28, Jason shared a Google Images result: "was hoping to save the image exactly", it
was filed as a PDF of Google's page in Paperless). A Google Images share is a share.google / google.*/search
link: Google's page, never the picture. Now:
- google.*/imgres?imgurl=<picture>: the picture link itself is used (downloaded and filed as a photo).
- share.google/... and google.*/search: refused with the one-tap way that keeps the exact image
  (long-press the picture > Share image), instead of a useless PDF in Paperless.
Run on a COPY of share.py (after patch_blocked.py)."""
import pathlib
import sys

p = pathlib.Path(sys.argv[1])
s = p.read_text()


def sub(old, new):
    global s
    assert s.count(old) == 1, old[:80]
    s = s.replace(old, new)


sub('''class _Skip(Exception):''', '''GOOGLE_WHY = ("Google shares its own page, not the picture. To keep the exact image: long-press the picture, "
              "tap Share image, then pick Novashare (or menu > Download, then share the file)")


def _google_host(host: str) -> bool:
    """True for google.com, www.google.co.uk, images.google.de ... (Google's own search hosts)."""
    parts = host.lower().split(".")
    if len(parts) >= 2 and parts[-2] == "google":                                   # google.com, google.de
        return True
    return len(parts) >= 3 and parts[-3] == "google" and parts[-2] in ("co", "com")  # google.co.uk, google.com.au


def _imgres_target(url: str) -> str | None:
    """T1067: google.*/imgres?imgurl=X -> X (the picture itself), when X is a public http(s) link. Else None."""
    u = urllib.parse.urlsplit(url)
    if not (_google_host(u.hostname or "") and u.path == "/imgres"):
        return None
    pic = (urllib.parse.parse_qs(u.query).get("imgurl") or [""])[0]
    return _public_url(pic) if pic.lower().startswith(("https://", "http://")) else None


def _google_page(url: str) -> bool:
    """T1067: a Google share or search link (share.google/..., google.*/search): Google's page, not a file."""
    u = urllib.parse.urlsplit(url)
    host = (u.hostname or "").lower()
    return host == "share.google" or (_google_host(host) and u.path in ("/search", "/imgres"))


class _Skip(Exception):''')
sub('''            safe = _public_url(link) if link else None
            if (mag := torrent.find_magnet(f"{url} {text}")):''', '''            safe = _public_url(link) if link else None
            if safe:
                safe = _imgres_target(safe) or safe   # T1067: a Google Images result link -> the picture itself
            if (mag := torrent.find_magnet(f"{url} {text}")):''')
sub('''            elif safe and link_route.enabled() and link_route.youtube_kind(safe):''', '''            elif safe and _google_page(safe):
                # T1067: printing Google's page filed a useless PDF in Paperless; say how to share the picture
                results.append({"name": link, "status": "refused", "why": GOOGLE_WHY})
            elif safe and link_route.enabled() and link_route.youtube_kind(safe):''')
p.write_text(s)
print("google links patched")
