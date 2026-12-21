"""12-18 Jason: screensaver goes public at relax.example.com; "Remove the ai art from the screensavers page
button as an option". Edits the /screen app in place on the NUC (backups first, by the caller); idempotent."""
import pathlib
A = pathlib.Path("/mnt/vault/media/screensaver/app")
def sub(t, a, b):
    assert t.count(a) == 1, a[:60]; return t.replace(a, b)
f = A / "screen-tv.js"; t = f.read_text()
if "12-18 no AI art" not in t:
    t = sub(t, '    A.chips($("wallMode"), [["live", "Live"], ["still", "Still"]], "wall", () => { syncMode(); A.nextPicture(); });\n',
        '    // 12-18 no AI art (Jason: "Remove the ai art from the screensavers page button as an option"): Live only\n'
        '    if (S.wall === "still") { S.wall = "live"; A.save(); }\n'
        '    $("wallMode").hidden = true; $("stillBox").hidden = true;\n')
    t = sub(t, "    const arts = A.IDX.art || [];\n    [...$(\"artGrid\").children]", "    const arts = [];\n    [...$(\"artGrid\").children]")
    t = sub(t, '    [...$("wallMode").children].forEach((b, n) => b.setAttribute("aria-pressed", String((n ? "still" : "live") === S.wall)));\n', "")
    f.write_text(t)
f = A / "screen.js"; t = f.read_text()
if "12-18 relax" not in t:
    t = sub(t, '    if (S.chan.startsWith("video:")) S.theme = S.chan.slice(6);\n',
        '    // 12-18 relax (public, no clips, no art): a saved video channel or still picture falls back to the lake\n'
        '    if (S.chan.startsWith("video:") && !(IDX.videos || []).length) S.chan = "outside:ivy-pond";\n'
        '    if (S.wall === "still") S.wall = "live";\n'
        '    if (S.chan.startsWith("video:")) S.theme = S.chan.slice(6);\n')
    f.write_text(t)
f = A / "index.html"; t = f.read_text()
if "relax.example.com" not in t:
    t = sub(t, "<title>Screensaver</title>", "<title>Relax</title>")
    t = sub(t, "     Choices are saved in this browser", "     12-18: public at relax.example.com (no sign-in; gallery /screen/ sends people there). No AI art.\n     Choices are saved in this browser")
    t = t.replace("20261218w7", "20261218w8")
    f.write_text(t)
print("ok")
