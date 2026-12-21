"""prf_probe.py - autopilot 2026-12-05, P2-SEC-abyss-passkey-re-check-step-up build step 1.
Asks: does Playwright's Chromium virtual authenticator (CDP WebAuthn, hasPrf) return a PRF result on create + get,
and is the output stable across two gets? Runs on a local about:blank-like page served from http://localhost (WebAuthn
needs a secure context; localhost counts). Prints only booleans and lengths, never the PRF bytes."""
import http.server, threading
from playwright.sync_api import sync_playwright

PAGE = b"""<!doctype html><title>prf</title><script>
async function run(){
 const salt=new Uint8Array(32).fill(7);
 const c=await navigator.credentials.create({publicKey:{challenge:crypto.getRandomValues(new Uint8Array(32)),
  rp:{name:"probe",id:"localhost"},user:{id:new Uint8Array(16),name:"p",displayName:"p"},
  pubKeyCredParams:[{type:"public-key",alg:-7}],authenticatorSelection:{residentKey:"required",userVerification:"required"},
  extensions:{prf:{eval:{first:salt}}}}});
 const ce=c.getClientExtensionResults();
 const get=async()=>{const a=await navigator.credentials.get({publicKey:{challenge:crypto.getRandomValues(new Uint8Array(32)),
  rpId:"localhost",userVerification:"required",allowCredentials:[{type:"public-key",id:c.rawId}],
  extensions:{prf:{eval:{first:salt}}}}});const r=a.getClientExtensionResults();
  return r.prf&&r.prf.results?new Uint8Array(r.prf.results.first):null;};
 const g1=await get(), g2=await get();
 return {create_enabled:!!(ce.prf&&ce.prf.enabled), get_len:g1?g1.length:0,
   stable:!!(g1&&g2&&g1.every((b,i)=>b===g2[i]))};
}</script>"""

class H(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200); self.send_header("Content-Type", "text/html"); self.end_headers(); self.wfile.write(PAGE)
    def log_message(self, *a): pass

srv = http.server.HTTPServer(("127.0.0.1", 0), H)
threading.Thread(target=srv.serve_forever, daemon=True).start()
with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_page()
    cdp = pg.context.new_cdp_session(pg)
    cdp.send("WebAuthn.enable")
    try:
        cdp.send("WebAuthn.addVirtualAuthenticator", {"options": {"protocol": "ctap2", "ctap2Version": "ctap2_1",
                 "transport": "internal", "hasResidentKey": True, "hasUserVerification": True,
                 "isUserVerified": True, "hasPrf": True}})
        print("hasPrf option accepted")
    except Exception as e:
        print("hasPrf option refused:", str(e)[:200])
    pg.goto("http://localhost:%d/" % srv.server_port)
    print("chromium", b.version, pg.evaluate("run()"))
    b.close()
srv.shutdown()
