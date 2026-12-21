"""12-18 relax Cast: /cast/ = the same app (strip the prefix) and the CSP allows Google's Cast scripts. In place."""
import pathlib
P = pathlib.Path("/home/user/nuc-homelab/web/Caddyfile.nuc"); t = P.read_text()
if "uri @cast strip_prefix /cast" not in t:
    a = "http://relax.example.com:8545 {\n\tbind 127.0.0.1\n"
    assert t.count(a) == 1
    t = t.replace(a, a + "\t# 12-18 Cast receiver URL (Cast console, App 66DA2DBC) = the same app; screen-cast.js sees /cast/ and runs as the TV\n"
                     "\t@cast path /cast /cast/*\n\turi @cast strip_prefix /cast\n")
    old = "script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; media-src 'self' https: blob:; connect-src 'self' https://api.open-meteo.com;"
    assert t.count(old) == 1
    t = t.replace(old, "script-src 'self' https://www.gstatic.com; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob: https://www.gstatic.com; media-src 'self' https: blob:; connect-src 'self' https://api.open-meteo.com https://www.gstatic.com wss:;")
with open(P, "r+") as f: f.seek(0); f.write(t); f.truncate()
print("ok")
