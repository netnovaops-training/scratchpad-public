"""edit_index.py - 12-17: orig/index.html -> new/index.html for the Living /home (no buttons, scene backdrop).
Exact-text replaces; each must match once."""
s = open("orig/index.html", encoding="utf-8").read()
def sub(a, b):
    global s
    assert s.count(a) == 1, a[:70]
    s = s.replace(a, b)
sub('<html lang="en" data-theme="deep-space">', '<html lang="en" data-theme="living">')
sub('<meta name="theme-color" content="#07050d" id="tc-dark">', '<meta name="theme-color" content="#0b1614" id="tc-dark">')
sub('<meta name="garden-src" content="garden.js?v=20261218b">\n<script src="theme-boot.js?v=20261217a"></script>\n', "")
sub('<link rel="stylesheet" href="themes/deep-space.css?v=20261209m">\n<link rel="stylesheet" href="themes/garden.css?v=20261217z">\n<link rel="stylesheet" href="home.css?v=20261217f">\n<script src="home.js?v=20261217j" defer></script>\n',
    '<link rel="stylesheet" href="themes/deep-space.css?v=20261209m">\n<link rel="stylesheet" href="home.css?v=20261217f">\n'
    '<link rel="stylesheet" href="living/living.css?v=20261218a">\n<link rel="stylesheet" href="themes/living.css?v=20261218a">\n'
    '<script src="home.js?v=20261218a" defer></script>\n'
    '<script src="living/living.js?v=20261218a" defer></script>\n<script src="living/living-clouds.js?v=20261218a" defer></script>\n'
    '<script src="living/living-shader.js?v=20261218a" defer></script>\n<script src="living/living-sky.js?v=20261218a" defer></script>\n'
    '<script src="living/living-story.js?v=20261218a" defer></script>\n<script src="living-home.js?v=20261218a" defer></script>\n'
    '<!-- 12-18 Living /home (Jason 12-17: "this theme replaces the older ones ... just time of day"): the background is a\n'
    '     Living Scene (living-home.js, one scene per day from living/rotation.json), real time + weather, no buttons. -->\n')
sub('''  <div class="horizon" aria-hidden="true"></div>
  <canvas class="lens" id="lens" aria-hidden="true"></canvas>
  <canvas class="lens" id="lens-hole" aria-hidden="true"></canvas>
  <div class="sky" aria-hidden="true"><i class="shoot s1"></i><i class="shoot s2"></i><i class="shoot s3"></i></div>
''', "")
sub('''      <button class="btn" id="pause" type="button">
        <svg class="i" aria-hidden="true"><use href="#i-pause"/></svg><span>Pause updates</span>
      </button>
      <a class="btn" id="scene-view" href="scenes/space/?view=scene" hidden>Space view</a>
''', "")
sub('''      <details class="prefs" id="prefs"><summary class="btn">Theme and garden</summary>
        <div class="prefs-body"><fieldset class="themes" id="themes"><legend>Theme</legend></fieldset></div>
      </details>
''', "")
sub('''  <canvas class="city" id="city" aria-hidden="true"></canvas>
</header>''', '''</header>''')
sub('<a class="skip" href="#main">Skip to your cards</a>\n',
    '<a class="skip" href="#main">Skip to your cards</a>\n<div class="scene" id="scene" aria-hidden="true"></div>\n')
sub('<button type="button" class="motion" id="motion-btn" aria-pressed="false">Motion off</button>', "")
sub('<main id="main" class="wrap" tabindex="-1">', '<div class="deck">\n<main id="main" class="wrap" tabindex="-1">')
sub('</footer>\n', '</footer>\n</div>\n')
sub('<p>Only you see this page. Each light refreshes every minute.</p>', '<p>Only you see this page. Your cards refresh every minute; the scene follows the time and weather where you are.</p>')
open("new/index.html", "w", encoding="utf-8", newline="\n").write(s)
print("ok", s.count("<button"))
