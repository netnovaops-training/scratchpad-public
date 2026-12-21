"""patch_build3.py - one-off: build_live theme color + Capital live build (2026-11-28)."""
from pathlib import Path
p = Path(__file__).with_name("build_city.py"); s = p.read_text(encoding="utf-8")
def rep(o, n):
    global s
    assert o in s, o[:60]; s = s.replace(o, n, 1)
rep('def build_live(out_dir, title, tokens, signclass, sky, theme, ongoing):', 'def build_live(out_dir, title, tokens, signclass, sky, theme, ongoing, color="#2B0820"):')
rep(r'<meta name=\"theme-color\" content=\"#2B0820\">\n"', r'<meta name=\"theme-color\" content=\"" + color + "\">\n"')
rep('    build("capital-week.html", "Capital District Week", "Alfa+Slab+One", CAPITAL_TOKENS, "", CAPITAL_SKY, {', '    cd = {')
i = s.index('    cd = {'); j = s.index('}})', i)
s = (s[:j] + '}}\n    build("capital-week.html", "Capital District Week", "Alfa+Slab+One", CAPITAL_TOKENS, "", CAPITAL_SKY, cd)\n'
     '    build_live(HERE / "live-capital", "This Week in the Capital District", CAPITAL_TOKENS, "", CAPITAL_SKY,\n'
     '               {**cd["theme"], "preview": ""}, cd["ongoing"], color="#1C2731")' + s[j + 3:])
p.write_text(s, encoding="utf-8"); print("ok")
