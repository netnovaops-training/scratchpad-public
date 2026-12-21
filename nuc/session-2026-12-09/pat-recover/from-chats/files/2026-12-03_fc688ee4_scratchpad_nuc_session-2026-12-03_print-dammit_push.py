"""push.py (2026-12-03): phone notifications (Web Push) for Print Dammit printer problems.

Jason 12-03: "I want in notifications for errors like the paper is out or jammed or the toner is low and to buy the
high density toner and send a link where cheap toner can be bought at".
- Each phone that taps "Turn on printer alerts" in the app sends its push subscription (POST /api/push/subscribe);
  saved in DATA/push.json with who sent it. Only real push services are accepted as endpoints (no other URL is
  ever contacted, so the endpoint cannot be used to make pat call into the LAN).
- watch(): a thread on pat reads the printer every 2 min (app.printer, CUPS/IPP) and notifies EVERY subscribed phone
  (Mom's and Jason's) when an alert first appears, again after 24 h if it is still there. "missing" (no printer
  queue yet) is ignored. Toner at or under 15% counts as "Toner is low".
- Toner / drum notifications open a shop page (tap the notification); everything else opens the app.
VAPID key: generated once on pat into DATA/vapid.pem (mode 600). It is a pat-local key like an ssh host key: it
only lets pat sign pushes to phones that subscribed here. The VAPID contact claim is the site URL, not an email.
Status: written 2026-12-03.
"""
import base64
import json
import os
import threading
import time
from pathlib import Path
from urllib.parse import urlparse

from cryptography.hazmat.primitives import serialization
from py_vapid import Vapid01
from pywebpush import WebPushException, webpush

# Cheapest seen 12-03 (web search): compatible high-yield TN-760 4-pack ~ $15 per cartridge at Walmart; the
# CompAndSave printer page is the steadier fallback (model page, not a marketplace listing). Prices change.
TONER_URL = ("https://www.walmart.com/ip/TN760-4PK-4000-Pages-TN760-TN-760-Hige-Yield-Toner-Cartridge-4-Pack-"
             "Compatible-for-Brother-HL-L2395DW-DCP-L2550DW-MFC-L2710DW-Printer/1272737668")
TONER_URL2 = "https://www.compandsave.com/brother/dcp/dcp-l2550dw-toner-cartridges"
DRUM_URL = TONER_URL2
TONER_LOW = 15
REMIND = 24 * 3600
PUSH_HOSTS = ("fcm.googleapis.com", "updates.push.services.mozilla.com", "web.push.apple.com")
TEXT = {   # alert -> (notification text, link)
    "Out of paper": ("Out of paper. Put paper in the tray.", "/"),
    "Paper is low": ("Paper is low. Add some paper soon.", "/"),
    "Paper jam": ("Paper jam. Open the front cover, take the drum out, pull the paper out slowly.", "/"),
    "Toner is low": ("Toner is low. Buy the HIGH-YIELD TN-760 toner. Tap to see a cheap one.", TONER_URL),
    "Out of toner": ("Out of toner. Buy the HIGH-YIELD TN-760 toner now. Tap to see a cheap one.", TONER_URL),
    "Drum is wearing out": ("The drum is wearing out. Buy a DR-730 drum. Tap to shop.", DRUM_URL),
    "Replace the drum": ("Time to replace the drum (DR-730). Tap to shop.", DRUM_URL),
}


class Push:
    """Subscriptions + sending + the printer watcher. `data` is the app's DATA dir; `lock` its LOCK."""

    def __init__(self, data: Path, lock: threading.Lock, site: str = "https://msdee.example.com"):
        self.subs_file, self.state_file, self.key_file = data / "push.json", data / "push-state.json", data / "vapid.pem"
        self.lock, self.site = lock, site
        if not self.key_file.exists():
            v = Vapid01()
            v.generate_keys()
            v.save_key(str(self.key_file))
            os.chmod(self.key_file, 0o600)
        self.vapid = Vapid01.from_file(str(self.key_file))

    def public_key(self) -> str:
        """applicationServerKey for the browser (base64url, uncompressed P-256 point)."""
        raw = self.vapid.public_key.public_bytes(serialization.Encoding.X962,
                                                 serialization.PublicFormat.UncompressedPoint)
        return base64.urlsafe_b64encode(raw).decode().rstrip("=")

    def _subs(self) -> dict:
        try:
            return json.loads(self.subs_file.read_text())
        except (OSError, ValueError):
            return {}

    def subscribe(self, sub, email: str) -> bool:
        """Save one browser subscription; False if it is not a real push service endpoint."""
        try:
            ep, keys = sub["endpoint"], sub["keys"]
            u = urlparse(ep)
            ok = (u.scheme == "https" and (u.hostname in PUSH_HOSTS or (u.hostname or "").endswith(".notify.windows.com"))
                  and isinstance(keys.get("p256dh"), str) and isinstance(keys.get("auth"), str) and len(ep) < 1000)
        except (KeyError, TypeError, AttributeError):
            return False
        if not ok:
            return False
        with self.lock:
            s = self._subs()
            s[ep] = {"sub": {"endpoint": ep, "keys": {"p256dh": keys["p256dh"][:200], "auth": keys["auth"][:100]}},
                     "by": email, "at": int(time.time())}
            self.subs_file.write_text(json.dumps(s))
        return True

    def send(self, body: str, url: str = "/", only: str = "") -> int:
        """Notify every subscribed phone (or only those of `only`); drops expired ones. Returns how many got it."""
        with self.lock:
            s = self._subs()
        sent, gone = 0, []
        payload = json.dumps({"title": "Print Dammit", "body": body, "url": url})
        for ep, row in s.items():
            if only and row.get("by") != only:
                continue
            try:
                webpush(row["sub"], payload, vapid_private_key=<redacted> vapid_claims={"sub": self.site}, ttl=86400,
                        timeout=20)
                sent += 1
            except WebPushException as e:
                if e.response is not None and e.response.status_code in (404, 410):
                    gone.append(ep)
                print(f"push failed: {str(e)[:120]}", flush=True)
            except Exception as e:  # noqa: BLE001 -- one bad phone must not stop the others
                print(f"push failed: {type(e).__name__}", flush=True)
        if gone:
            with self.lock:
                s = self._subs()
                for ep in gone:
                    s.pop(ep, None)
                self.subs_file.write_text(json.dumps(s))
        return sent

    @staticmethod
    def alerts_of(p: dict) -> set:
        """Alert names from app.printer()'s answer (toner % folded in; 'missing' = none)."""
        if p.get("state") == "missing":
            return set()
        a = set(p.get("alerts") or [])
        if isinstance(p.get("toner"), int) and 0 <= p["toner"] <= TONER_LOW and "Out of toner" not in a:
            a.add("Toner is low")
        return a

    def check(self, p: dict) -> list:
        """Compare with last time, notify new/24 h-old alerts, remember. Returns what was sent."""
        try:
            st = json.loads(self.state_file.read_text())
        except (OSError, ValueError):
            st = {}
        now, out = time.time(), []
        alerts = self.alerts_of(p)
        for a in sorted(alerts):
            if a not in st or now - st[a] >= REMIND:
                text, url = TEXT.get(a, (a + ".", "/"))
                self.send(text, url)
                st[a] = now
                out.append(a)
        for a in [a for a in st if a not in alerts]:
            st.pop(a)
        self.state_file.write_text(json.dumps(st))
        return out

    def watch(self, printer, every: int = 120):
        """Background loop: printer() every `every` s -> check()."""
        def loop():
            while True:
                try:
                    self.check(printer())
                except Exception as e:  # noqa: BLE001 -- keep watching
                    print(f"push watch: {type(e).__name__}: {str(e)[:120]}", flush=True)
                time.sleep(every)
        threading.Thread(target=loop, daemon=True).start()
