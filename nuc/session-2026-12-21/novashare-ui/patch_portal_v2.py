"""patch_portal_v2.py (2026-12-21): splice portal_v2_share (Save / Save + share / Share only) into the /v2 page."""
p = "portal_v2.py"
s = open(p).read()


def rep(old, new):
    global s
    assert s.count(old) == 1, old[:60]
    s = s.replace(old, new)


rep("import site_assets\nimport themes\n", "import portal_v2_share\nimport site_assets\nimport themes\n")
rep("    return CSS + theme + resume + themes.svg_parts(t.get(\"mark\", \"\"))[1] + \"\\n\"",
    "    return CSS + portal_v2_share.CSS + theme + resume + themes.svg_parts(t.get(\"mark\", \"\"))[1] + \"\\n\"")
rep("def _js() -> str:\n    return portal.SW_REGISTER + JS + ",
    "def _js() -> str:\n    # 2026-12-21: Save / Save + share / Share only (portal_v2_share.JS) goes inside the IIFE, just before drop().\n"
    "    js = JS.replace(\"\\n  drop();\\n})();\", portal_v2_share.JS + \"\\n  drop();\\n})();\")\n"
    "    assert js != JS, \"portal_v2_share splice point moved\"\n"
    "    return portal.SW_REGISTER + js + ")
rep("    picker = \"1\" if dropconfig.BRAND.get(\"theme\") == \"horizon\" else \"0\"\n",
    "    picker = \"1\" if dropconfig.BRAND.get(\"theme\") == \"horizon\" else \"0\"\n"
    "    import pick                         # 2026-12-21: Abyss's origin for Jason only (Save / Share only choice)\n"
    "    abyss = html.escape(pick.abyss_url(person or \"\") or \"\", quote=True)\n")
rep('data-picker="{picker}" data-apps="{apps}">', 'data-picker="{picker}" data-apps="{apps}" data-abyss="{abyss}">')
open(p, "w").write(s)
print("ok")
