#!/usr/bin/env python3
"""test_music_share.py - can a person WITHOUT a household sign-in get one music track from Abyss? (2026-12-09)

Ticket P2-API-share-music-without-sso-through-novashare, plan step 1 (autopilot). The question was whether music
needs new server code. Finding before this test: Abyss managed shares (/shares, managed.py) are type-agnostic except
"stream" (in my container), which allows only image/video; the viewers (view.js, aview.js) already play "audio".
Novashare's own person-to-person send (relay.py / receive.py) needs the household sign-in on BOTH ends
(devices.guard), so it cannot reach someone without an account. So this test proves the existing Guest link path
for a sound file, with no change to app code:

    docker build --target test -t abyss-music-test . && docker run --rm abyss-music-test python test_music_share.py

It reuses the helpers of test_managed.py (everything above its "V1 =" line: env setup, the Python twins of the
browser crypto, new_item / add_version / new_link / open_ / download / decrypt) by exec, so the crypto twins exist
in one place only. Talks to nothing live. PASS/FAIL per check, exit 1 on any FAIL.
"""
import os
import sys

_src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "test_managed.py")).read()
exec(_src[:_src.index("\nV1 = ")])  # noqa: S102  (our own test file, same folder; defines the helpers + app)

TRACK = b"ID3\x04\x00MUSIC-TRACK-PLAINTEXT " + os.urandom(5000)
FNAME = "01 Test Artist - Song.mp3"

with TestClient(abyss.app, headers={"Origin": "https://abyss.example.test"}) as c:  # noqa: F821
    now = int(time.time())  # noqa: F821
    r, mid, km = new_item(c, "song")  # noqa: F821
    check("make named item 'song' -> 201", r.status_code == 201, r.status_code)  # noqa: F821
    rv, vid = add_version(c, mid, km, TRACK, fname=FNAME, mime=b"audio/mpeg", typ="audio")  # noqa: F821
    check("add a sound version (type audio, audio/mpeg) -> 201", rv.status_code == 201, rv.status_code)  # noqa: F821

    # 1. guest Download link: the friend has no account, only the link (key in the URL fragment = k1 here)
    rg, gg, kg, tg = new_link(c, mid, km, "Friend", mode="download", guest=True, max_downloads=3,  # noqa: F821
                              until=now + 7 * DAY)  # noqa: F821
    check("guest Download link on a sound -> 201", rg.status_code == 201, rg.status_code)  # noqa: F821
    jg = open_(c, tg, kg).json()  # noqa: F821
    d = download(c, tg, kg, jg)  # noqa: F821
    plain, name = decrypt(jg, kg, d.content) if d.status_code == 200 else (b"", "")  # noqa: F821
    check("guest gets the track byte for byte, and its file name", d.status_code == 200 and plain == TRACK
          and name == FNAME, d.status_code)  # noqa: F821

    # 2. guest View-only (listen, nothing offered to save): protected viewer, file once per open
    _, gv, kv_, tv = new_link(c, mid, km, "Listener", mode="view", guest=True, until=now + DAY)  # noqa: F821
    jv = open_(c, tv, kv_).json()  # noqa: F821
    b = c.get("/api/a/%s/item/%s" % (tv, jv["items"][0]["id"]), headers=sess_h(kv_, jv))  # noqa: F821
    check("guest view-only: aview page, no /download, the sound once then 410",
          "aview.js" in c.get("/a/" + tv).text and download(c, tv, kv_, jv).status_code == 403  # noqa: F821
          and b.status_code == 200 and decrypt(jv, kv_, b.content)[0] == TRACK  # noqa: F821
          and c.get("/api/a/%s/item/%s" % (tv, jv["items"][0]["id"]), headers=sess_h(kv_, jv)).status_code == 410)  # noqa: F821

    # 3. "in my container" stays image/video only: a sound pinned to stream is refused (known limit, by design)
    check("stream link pinned to the sound -> 400",
          new_link(c, mid, km, "S", mode="stream", version=vid)[0].status_code == 400)  # noqa: F821

    # 4. without the key (no proof header) the server gives nothing
    check("open without the link's key -> refused", c.post("/api/a/%s/open" % tg).status_code in (401, 403))

    # 5. revoke ends it at once
    c.post("/api/managed/%s/grants/%s/revoke" % (mid, gg), json={}, headers=ADMIN_H)  # noqa: F821
    check("revoked guest link -> 410", open_(c, tg, kg).status_code == 410)  # noqa: F821

    # 6. the server never stored the track or its name in plain text
    st = store_bytes()  # noqa: F821
    check("store holds no plaintext audio and no file name", b"MUSIC-TRACK-PLAINTEXT" not in st
          and FNAME.encode() not in st)  # noqa: F821
    check("alert lines hold no token or email", tg not in alerts() and "@" not in alerts())  # noqa: F821

print("ALL PASS" if ok_all else "SOME FAILED", flush=True)  # noqa: F821
sys.exit(0 if ok_all else 1)  # noqa: F821
