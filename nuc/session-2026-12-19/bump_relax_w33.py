"""12-19 relax: Cloudflare keeps every response 4 h (max-age=14400, 404s too), so the plant pack moved lib/ -> pack/
and the URLs that carry its settings get new versions (plants V p3, add-ons w33, living-screen.js w33)."""
R = "/mnt/vault/media/screensaver/app"


def ed(p, a, b):
    s = open(p).read(); assert s.count(a) == 1, (p, a); s = s.replace(a, b)
    with open(p, "r+") as f:
        f.write(s); f.truncate()


ed(R + "/living/addons/plants/addon.js", 'V = "?v=20261219p2"', 'V = "?v=20261219p3"')
ed(R + "/living-screen.js", 'window.Living.addons("living/", "20261219w32")', 'window.Living.addons("living/", "20261219w33")')
ed(R + "/living.html", "living-screen.js?v=20261219w32", "living-screen.js?v=20261219w33")
print("ok")
