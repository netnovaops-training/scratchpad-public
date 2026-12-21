"""Patch roomcam/sound.py: ignore machine-hum YAMNet labels (2026-12-08, Jason: camera too sensitive beside NAS/NUC)."""
import sys
p = sys.argv[1]
s = open(p).read()
old = 'IGNORE = DOG | {"Silence"}'
new = ('# 2026-12-08 Jason: too many events; the mic sits beside the NAS and NUC. Machine hum / room tone ignored.\n'
       'MACHINE = {"Mechanical fan", "White noise", "Pink noise", "Inside, small room", "Hum", "Buzz", "Static",\n'
       '           "Air conditioning", "Noise", "Environmental noise", "Mains hum"}\n'
       'IGNORE = DOG | MACHINE | {"Silence"}')
if s.count(old) != 1:
    sys.exit("pattern not found once")
open(p, "w").write(s.replace(old, new))
print("patched")
