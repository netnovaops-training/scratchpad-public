"""LIVE Jellyfin access test for a throwaway guest (Test-Media), 2026-12-02.

Invite -> passkey (CDP virtual authenticator) -> household SSO into media.example.com -> read the Jellyfin
token the SSO page stores -> check what this user can see and that writes and settings are refused.
argv: invite code. Prints results only, never tokens.
"""
import json
import sys

from playwright.sync_api import sync_playwright

AUTH = "https://example.com/auth"
MEDIA = "https://media.example.com"
code = sys.argv[1]

with sync_playwright() as p:
    b = p.chromium.launch()
    ctx = b.new_context(**p.devices["Pixel 7"])
    page = ctx.new_page()
    cdp = ctx.new_cdp_session(page)
    cdp.send("WebAuthn.enable", {"enableUI": False})
    cdp.send("WebAuthn.addVirtualAuthenticator", {"options": {
        "protocol": "ctap2", "transport": "internal", "hasResidentKey": True,
        "hasUserVerification": True, "isUserVerified": True, "automaticPresenceSimulation": True}})
    page.goto(f"{AUTH}/invite?c={code}")
    with page.expect_response(lambda r: "passkey/login/finish" in r.url, timeout=30000) as fin:
        page.click("#pk-invite button[type=submit]")
    print("1 invite -> passkey -> signed in:", fin.value.status)

    lp = ctx.new_page()
    lp.goto(f"{MEDIA}/web/#/login.html")
    lp.wait_for_timeout(4000)
    print("2 login page has SSO button:", lp.locator("button.un-sso").count() > 0,
          "| raw path shown:", "scratchpad" in lp.content())

    page.goto(f"{MEDIA}/sso/OID/start/household")
    page.wait_for_url(lambda u: "/web/" in u, timeout=45000)
    page.wait_for_timeout(4000)
    creds = page.evaluate("localStorage.getItem('jellyfin_credentials')")
    srv = json.loads(creds)["Servers"][0] if creds else {}
    tok, uid = srv.get("AccessToken"), srv.get("UserId")
    print("3 SSO into Jellyfin:", bool(tok))
    h = {"Authorization": f'MediaBrowser Token="{tok}"'}
    me = page.request.get(f"{MEDIA}/Users/{uid}", headers=h).json()
    pol = me["Policy"]
    print("4 user:", me["Name"], "| admin:", pol["IsAdministrator"], "| delete:", pol["EnableContentDeletion"],
          "| live TV:", pol["EnableLiveTvAccess"], "| all folders:", pol["EnableAllFolders"],
          "| download:", pol["EnableContentDownloading"])
    views = page.request.get(f"{MEDIA}/Users/{uid}/Views", headers=h).json()["Items"]
    print("5 libraries seen:", sorted(v["Name"] for v in views))
    lt = page.request.get(f"{MEDIA}/LiveTv/Channels?userId={uid}", headers=h)
    print("6 Live TV channels:", lt.status, (lt.json().get("TotalRecordCount") if lt.ok else ""))
    cfg = page.request.post(f"{MEDIA}/System/Configuration", headers={**h, "Content-Type": "application/json"},
                            data="{}")
    print("7 change server settings:", cfg.status)
    items = page.request.get(f"{MEDIA}/Users/{uid}/Items?Recursive=true&Limit=1&IncludeItemTypes=Movie,Video",
                             headers=h).json()["Items"]
    if items:
        d = page.request.delete(f"{MEDIA}/Items/{items[0]['Id']}", headers=h)
        print("8 delete a video:", d.status)
    pw = page.request.post(f"{MEDIA}/Users/{uid}/Policy", headers={**h, "Content-Type": "application/json"},
                           data=json.dumps({**pol, "IsAdministrator": True}))
    print("9 make self admin:", pw.status)
    b.close()
