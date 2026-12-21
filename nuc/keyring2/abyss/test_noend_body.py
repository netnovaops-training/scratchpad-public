
# ---- test_noend.py (2026-11-24): /new shareable link with "No end date" (grant kind "open"). Built by patch_new.py
# from test_share.py's helpers above + this body. Checks: an open link is made; the share gets no_end, no ends_at;
# a recipient opens it (and again: many times); the sweep, even a year on, never deletes it; it still answers after
# the hour that drops a share with no link; Revoke stops it; a dated link next to it keeps working; list shows no_end.
with TestClient(abyss.app, headers={"Origin": "https://abyss.example.test"}) as c:
    r, ri, sid, ks, iid = new_share(c)
    check("share + file", r.status_code == 201 and ri.status_code == 201)
    rL, gO, k1O, tO = new_link(c, sid, ks, "Ana", kind="open")
    check("a No end date link (kind open) -> 201", rL.status_code == 201 and tO, rL.text)
    a = rec(sid)
    check("share: no_end, no ends_at", a.get("no_end") is True and not a.get("ends_at"))
    st, j, data, name = view(c, tO, k1O)
    check("recipient opens it, original bytes", st == 200 and data == ORIGINAL, st)
    st2, _, data2, _ = view(c, tO, k1O)
    check("and opens it again", st2 == 200 and data2 == ORIGINAL, st2)
    info = c.get("/api/a/" + tO).json()
    check("info: until is null (the viewer says until the sender stops it)", info.get("until") is None, info)
    album.sweep(time.time() + 3700)
    album.sweep(time.time() + 400 * 86400)
    st3, _, data3, _ = view(c, tO, k1O)
    check("a year of sweeps later: still there", st3 == 200 and data3 == ORIGINAL and not rec(sid).get("ended_at"), st3)
    now = int(time.time())
    rD, gD, k1D, tD = new_link(c, sid, ks, "Ben", until=now + 2 * 86400)
    check("a dated link next to it -> 201, no_end kept", rD.status_code == 201 and rec(sid).get("no_end") is True)
    row = next(s for s in c.get("/api/share/list", headers=ADMIN_H).json()["shares"] if s["id"] == sid)
    check("list shows no_end and the open link live with no until",
          row["no_end"] is True and any(g["id"] == gO and g["state"] == "live" and g["until"] is None for g in row["links"]))
    rv = c.post("/api/share/%s/grants/%s/revoke" % (sid, gO), headers=ADMIN_H, json={})
    st4, _, _, _ = view(c, tO, k1O)
    check("Revoke stops the No end date link", rv.status_code == 200 and st4 == 410, (rv.status_code, st4))
    st5, _, data5, _ = view(c, tD, k1D)
    check("the dated link still works", st5 == 200 and data5 == ORIGINAL, st5)
    check('a share link of kind "once" is still refused', new_link(c, sid, ks, "X", kind="once")[0].status_code == 400)
    check("kind until without a date is still refused", new_link(c, sid, ks, "X", until=None)[0].status_code == 400)
print("ALL PASS" if ok_all else "SOME FAILED", flush=True)
sys.exit(0 if ok_all else 1)
