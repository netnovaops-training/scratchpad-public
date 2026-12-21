"""T1066 live config: compose flag (Android share straight to the library) + Caddy door for /capture. COPIES only."""
import pathlib
import sys

compose, caddy = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2])

s = compose.read_text()
old = "      - INTAKE_MAX_MB=10240\n"
assert s.count(old) == 1
s = s.replace(old, old + (
    "      # T1066 (2026-11-28, Jason: no picker, \"no extra steps\"): the Share menu goes straight to the library\n"
    "      # (/sending), as before E2E step 5. The picker (People / devices / Abyss) is off; atomic_ui.SW is the old text.\n"
    "      # Undo: delete this line and recreate intake.\n"
    "      - INTAKE_SHARE_PICKER=0\n"))
compose.write_text(s)

c = caddy.read_text()
anchor = "\thandle /__sso* {\n\t\treverse_proxy 127.0.0.1:8113 {\n\t\t\theader_up X-Forwarded-Host {host}\n\t\t}\n\t}\n"
i = c.index("drop.home.example.net:8543 {")
j = c.index(anchor, i)
assert c.count(anchor) >= 1 and j > i
door = (anchor +
        "\n\t# T1066 (2026-11-28): \"Save from anywhere\". POST/OPTIONS /capture is the helpers' door (SingleFile,\n"
        "\t# Windows Send to, iPhone Shortcut): NO sign-in page, the app checks the per-device key in\n"
        "\t# Authorization: Bearer (capture.py). X-Auth-* are already stripped above. Everything else under /capture\n"
        "\t# (the key page) stays behind sign-in in the generic handle below.\n"
        "\t@capture_door {\n\t\tpath /capture\n\t\tmethod POST OPTIONS\n\t}\n"
        "\thandle @capture_door {\n\t\trequest_body {\n\t\t\tmax_size 11000MB\n\t\t}\n"
        "\t\treverse_proxy 192.168.1.86:8100 {\n\t\t\timport appproxy\n\t\t\theader_up X-Drop-Key {env.DROP_KEY}\n"
        "\t\t\ttransport http {\n\t\t\t\tread_timeout 6h\n\t\t\t}\n\t\t}\n\t}\n")
c = c[:j] + door + c[j + len(anchor):]
caddy.write_text(c)
print("compose + caddy patched")
