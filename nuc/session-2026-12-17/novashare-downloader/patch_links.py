"""Novashare links -> MeTube for every downloadable video site (2026-12-17, Jason: "do all 3 ... turn on for all
adult videos to go private"). Patches intake link_route.py, share.py, portal.py in place; asserts each anchor once."""
import pathlib, sys
D = pathlib.Path(sys.argv[1])
def sub(f, a, b):
    p = D / f; s = p.read_text()
    assert s.count(a) == 1, (f, a[:70]); p.write_text(s.replace(a, b))

sub("link_route.py", '''FOLDER = {"mp3": os.environ.get("METUBE_FOLDER_AUDIO", "music"),
          "mp4": os.environ.get("METUBE_FOLDER_VIDEO", "video")}''',
'''FOLDER = {"mp3": os.environ.get("METUBE_FOLDER_AUDIO", "music"),
          "mp4": os.environ.get("METUBE_FOLDER_VIDEO", "video"),
          "private": os.environ.get("METUBE_FOLDER_PRIVATE", "To Novashare/private")}

# 2026-12-17 (Jason): not only YouTube. MeTube is yt-dlp, which pulls the video out of a page on ~1,800 sites
# (checked: the Pi's copy has the XVideos extractor). Video sites below go to MeTube as mp4; ADULT ones always
# land in the private folder (download-scan files To Novashare/private/ on the private video shelf), and so does
# any video whose note says "private". A host matches itself and its subdomains (www., m., de., ...).
VIDEO_SITES = {"vimeo.com", "dailymotion.com", "twitch.tv", "tiktok.com", "instagram.com", "facebook.com",
               "fb.watch", "x.com", "twitter.com", "reddit.com", "v.redd.it", "streamable.com", "rumble.com",
               "bilibili.com", "soundcloud.com", "bandcamp.com", "archive.org", "odysee.com", "bitchute.com"}
ADULT_SITES = {"xvideos.com", "xvideos.red", "xnxx.com", "pornhub.com", "pornhubpremium.com", "xhamster.com",
               "xhamster.desi", "redtube.com", "youporn.com", "tube8.com", "spankbang.com", "eporner.com",
               "motherless.com", "txxx.com", "hclips.com", "porntrex.com", "tnaflix.com", "empflix.com",
               "thisvid.com", "noodlemagazine.com", "beeg.com", "porn.com", "4tube.com", "porntube.com",
               "sunporno.com", "drtuber.com", "nuvid.com", "xtube.com", "manyvids.com", "onlyfans.com",
               "fansly.com", "chaturbate.com", "stripchat.com", "camsoda.com", "boyfriendtv.com", "gaytube.com"}
_PRIVATE_WORD = re.compile(r"\\bprivate\\b", re.I)


def _site(host: str, sites: set) -> bool:
    return any(host == d or host.endswith("." + d) for d in sites)


def video_kind(url: str | None) -> str | None:
    """"music"/"video" for YouTube (youtube_kind), "adult" for an adult video site, "video" for another video
    site, else None (the link keeps its old path: file download or PDF of the page)."""
    yk = youtube_kind(url)
    if yk:
        return yk
    try:
        p = urllib.parse.urlsplit((url or "").strip())
    except ValueError:
        return None
    if p.scheme not in ("http", "https") or not p.hostname or not p.path.strip("/"):
        return None                                  # a bare home page is not a video
    host = p.hostname.lower()
    if _site(host, ADULT_SITES):
        return "adult"
    if _site(host, VIDEO_SITES):
        return "video"
    return None


def wants_private(kind: str | None, text: str | None) -> bool:
    """Adult sites always; any other video when the shared note says "private"."""
    return kind == "adult" or bool(_PRIVATE_WORD.search(text or ""))''')

sub("link_route.py", '''def metube_payload(url: str, fmt: str) -> dict:''', '''def metube_payload(url: str, fmt: str, folder: str | None = None) -> dict:''')
sub("link_route.py", '''    body.update(url=url, folder=FOLDER[fmt], auto_start=True)''', '''    body.update(url=url, folder=folder or FOLDER[fmt], auto_start=True)''')
sub("link_route.py", '''async def send_to_metube(url: str, fmt: str, client: httpx.AsyncClient | None = None) -> dict:''',
'''async def send_to_metube(url: str, fmt: str, client: httpx.AsyncClient | None = None, private: bool = False) -> dict:''')
sub("link_route.py", '''        r = await client.post(f"{METUBE}/add", json=metube_payload(url, fmt))''',
'''        folder = FOLDER["private"] if private and fmt == "mp4" else None
        r = await client.post(f"{METUBE}/add", json=metube_payload(url, fmt, folder))''')
sub("link_route.py", '''    where = "Navidrome (music)" if fmt == "mp3" else "Jellyfin (videos)"''',
'''    where = ("Navidrome (music, YouTube Downloads)" if fmt == "mp3" else
             "your private videos after a virus check" if private else "Jellyfin (videos) after a virus check")''')

sub("share.py", '''            elif safe and link_route.enabled() and link_route.youtube_kind(safe):''',
'''            elif safe and link_route.enabled() and (vk := link_route.video_kind(safe)):''')
sub("share.py", '''                row = await link_route.send_to_metube(safe, link_route.pick_format(safe, f"{text} {title}"))''',
'''                # 2026-12-17: every video site, not only YouTube; adult sites (or a "private" note) -> private folder,
                # and only for people allowed a private shelf (drop.toml PRIVATE_OK); anyone else is refused.
                from dropconfig import PRIVATE_OK as _PRIV
                fmt = "mp4" if vk == "adult" else link_route.pick_format(safe, f"{text} {title}")
                priv = fmt == "mp4" and link_route.wants_private(vk, f"{text} {title}")
                if priv and email not in _PRIV:
                    row = {"name": link, "status": "refused", "why": "private videos are not switched on for this account"}
                else:
                    row = await link_route.send_to_metube(safe, fmt, private=priv)''')

sub("portal.py", '''        yt_note = ("A YouTube link is saved as a video (mp4). Put <strong>mp3</strong> or "
                   "<strong>song</strong> in the note to keep only the sound.")''',
'''        yt_note = ("A video link (YouTube and most video sites) is downloaded as a video. Put <strong>mp3</strong> or "
                   "<strong>song</strong> in the note to keep only the sound, or <strong>private</strong> to keep it private. "
                   "Adult sites always go to private.")''')
print("ok")
