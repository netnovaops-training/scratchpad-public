# 12-18 better-interface fixes for the /home garden hero (applied after patch_homeseason.py).
# Evidence (audit_home.py, rendered pixels, winter+summer, desk+phone): shelf labels 1.27-1.3:1 and "All 45 online"
# 1.1:1 on the light photo page (need 4.5); 16 app status lines cut off with no way back on phone;
# card photo shown as a grey 18-72% smear behind the card's right half.
import sys
css = sys.argv[2]
c = open(css, encoding="utf-8", newline="").read()
assert "12-18 better-interface" not in c
c += '''
/* ---------- 12-18 better-interface fixes ---------- */
/* section labels sit on the photo page: same dark pane as the cards, light ink on it */
[data-theme="garden"].ghero .sec-h, [data-theme="garden"].ghero section.shelf > h3 { width: fit-content; max-width: 100%;
  padding: .35rem .8rem; border-radius: 12px; background: color-mix(in oklab, var(--surface) 94%, transparent);
  box-shadow: 0 1px 2px rgb(0 0 0 / .18), 0 6px 18px rgb(0 0 0 / .14); }
[data-theme="garden"].ghero .sec-h h2, [data-theme="garden"].ghero section.shelf > h3 { color: var(--ink); text-shadow: none; }
[data-theme="garden"].ghero .sec-h p { color: var(--ink-2); }
/* the page photo stays a quiet backdrop so the cards read first */
[data-theme="garden"].ghero body::before { filter: blur(8px) saturate(.85); }
/* card plant photo: a framed picture on the right (::after, own rounded corners), solid card colour under the words.
   Was a grey smear (18-72% mix), then a blown-out white panel when the photo had a light background. */
@media (min-width: 900px) {
  [data-theme="garden"].ghero .card.gphoto { padding-inline-end: calc(34% + 16px); background: var(--surface); }
  [data-theme="garden"].ghero .card.gphoto::after { content: ""; position: absolute; inset: 10px 10px 10px auto; width: 34%;
    border-radius: 12px; background: var(--gphoto) center / cover no-repeat; pointer-events: none;
    box-shadow: inset 0 0 0 1px rgb(255 255 255 / .1); filter: brightness(.86) saturate(.95); }
}
/* app status: wrap to a second line instead of cutting off ("Online, 195 ms", "No check for this page yet") */
[data-theme="garden"].ghero .app .s { flex-wrap: wrap; row-gap: 4px; }
[data-theme="garden"].ghero .app .s > span:not(.mood):not(.dot) { white-space: normal; overflow: visible; text-overflow: clip; }
/* the wrapped status needs room: cards keep their square look but grow instead of overlapping the description */
[data-theme="garden"].ghero .app, [data-theme="garden"].ghero .app.big { aspect-ratio: auto; min-height: 12.5rem; }
@media (max-width: 520px) { [data-theme="garden"].ghero .app, [data-theme="garden"].ghero .app.big { min-height: 11rem; } }
'''
open(css, "w", encoding="utf-8", newline="").write(c)
print("ok")
