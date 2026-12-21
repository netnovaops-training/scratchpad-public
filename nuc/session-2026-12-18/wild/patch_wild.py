"""12-18 Jason: "No mowers or trimmers ... a pond in the wilderness ... only crickets and stuff like that".
Garden profile = nature sounds only (no mower, trimmer, kids, dog, sprinkler, suburb, chimes, train, tin roof, fire, clock).
The train schedule reads the profile, so with no train_distant here it never plays on the pond."""
import sys, re
p = sys.argv[1]; s = open(p, encoding="utf-8").read()
new = '''    garden: { clear: [["breeze_calm", "birds_morning"], ["bees", "cicadas"]],   // 12-18 wilderness only
      night: [["crickets_night"], ["breeze_calm"]],
      rain: [["rain_leaves", "rain_light"], ["wind_gusts"]], storm: [["rain_heavy"], ["thunder_distant", "wind_gusts"]],
      wind: [["wind_gusts"], ["breeze_calm"]], snow: [["blizzard"], ["wind_gusts"]],'''
s2, n = re.subn(r'    garden: \{ clear: .*?\n      wind: \[\["wind_gusts"\].*?snow: \[\["blizzard"\], \[.*?\]\],', new, s, flags=re.S)
assert n == 1 or "12-18 wilderness only" in s, n
open(p, "w", encoding="utf-8", newline="").write(s2)
print("patched", n)
