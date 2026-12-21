"""LIVE Android-profile (Pixel 7, Chrome) end-to-end test of a guest invite on example.com (2026-12-02).

Needs: ssh -N -L 18113:127.0.0.1:18113 server@100.64.0.10 running, and the code in argv[1].
Chromium with a CDP virtual authenticator (platform, resident keys, user verification) stands in for a phone.
Steps: open invite -> make passkey -> auto sign-in -> whoami; second browser: sign in with the same passkey;
reuse of the spent link must be refused. Prints step results only, never the code or cookies.
"""
import json
import sys

from playwright.sync_api import sync_playwright

BASE = "https://example.com/auth"
code = sys.argv[1]


def add_authenticator(page):
    cdp = page.context.new_cdp_session(page)
    cdp.send("WebAuthn.enable", {"enableUI": False})
    a = cdp.send("WebAuthn.addVirtualAuthenticator", {"options": {
        "protocol": "ctap2", "transport": "internal", "hasResidentKey": True,
        "hasUserVerification": True, "isUserVerified": True, "automaticPresenceSimulation": True}})
    return cdp, a["authenticatorId"]


with sync_playwright() as p:
    b = p.chromium.launch()
    ctx = b.new_context(**p.devices["Pixel 7"])
    page = ctx.new_page()
    cdp, aid = add_authenticator(page)
    r = page.goto(f"{BASE}/invite?c={code}")
    print("1 invite page:", r.status, "| has form:", page.locator("#pk-invite").count() == 1)
    if page.locator("input[name=pk_name]").count():
        page.fill("input[name=pk_name]", "Test Pixel")
    # Sandbox has no Caddy, so "/" after sign-in loops; the login/finish answer is what matters.
    with page.expect_response(lambda r: "passkey/login/finish" in r.url, timeout=20000) as fin:
        page.locator("#pk-invite [type=submit], #pk-invite button").first.click()
    print("2 passkey made + auto sign-in, login/finish:", fin.value.status)
    who = page.request.get(f"{BASE}/whoami")
    print("3 whoami:", who.status, (who.text()[:80].replace(code, "<code>")))
    creds = cdp.send("WebAuthn.getCredentials", {"authenticatorId": aid})["credentials"]
    print("4 passkeys on device:", len(creds), "| rpId:", creds[0]["rpId"] if creds else None)

    # Fresh browser, same passkey: a plain sign-in through the sign-in page.
    ctx2 = b.new_context(**p.devices["Pixel 7"])
    page2 = ctx2.new_page()
    cdp2, aid2 = add_authenticator(page2)
    for c in creds:
        cdp2.send("WebAuthn.addCredential", {"authenticatorId": aid2, "credential": c})
    r_si = page2.goto(f"{BASE}/signin")
    print("5a sign-in page:", r_si.status, "| ids:", page2.eval_on_selector_all("[id^=pk]", "e => e.map(x => x.id)"))
    # The same calls the sign-in page's passkey button makes (login/start -> device -> login/finish).
    st = page2.evaluate("""async () => {
      const b64 = s => Uint8Array.from(atob(s.replace(/-/g,'+').replace(/_/g,'/')), c => c.charCodeAt(0));
      const u = b => btoa(String.fromCharCode(...new Uint8Array(b))).replace(/\\+/g,'-').replace(/\\//g,'_').replace(/=+$/,'');
      const s = await (await fetch('passkey/login/start', {method:'POST', headers:{'Content-Type':'application/json'}, body:'{}'})).json();
      const pk = s.options.publicKey; pk.challenge = b64(pk.challenge);
      const c = await navigator.credentials.get({publicKey: pk});
      const r = c.response;
      const f = await fetch('passkey/login/finish', {method:'POST', headers:{'Content-Type':'application/json'},
        body: JSON.stringify({token: s.token, next: '/', credential: {id: c.id, rawId: u(c.rawId), type: c.type,
          extensions: {}, response: {authenticatorData: u(r.authenticatorData), clientDataJSON: u(r.clientDataJSON),
          signature: u(r.signature), userHandle: r.userHandle ? u(r.userHandle) : null}}})});
      return f.status; }""")
    print("5b second browser login/finish:", st)
    who2 = page2.request.get(f"{BASE}/whoami")
    print("5 second browser sign-in, whoami:", who2.status, who2.text()[:80])

    # The spent link must now be refused.
    ctx3 = b.new_context()
    r3 = ctx3.new_page().goto(f"{BASE}/invite?c={code}")
    print("6 reuse of spent link:", r3.status)
    b.close()
