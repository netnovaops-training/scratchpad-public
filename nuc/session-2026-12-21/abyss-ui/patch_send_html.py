"""patch_send_html.py (2026-12-21): Abyss /new -> Send/Albums/Sent nav, How card + views stepper, only-view/only-sent."""
def rep(s, old, new):
    assert s.count(old) == 1, old[:70]
    return s.replace(old, new)

p = "send.html"
s = open(p).read()
s = rep(s, '<nav class="anav" aria-label="Abyss pages"><a href="/new" aria-current="page">New</a><a href="/album/">Albums</a><a href="/shares">Shares</a></nav>',
        '<!-- 2026-12-21 (P1-UI-abyss-novashare-simplify-memory-send): Send · Albums · Sent. /sent is this page (how.js). -->\n'
        '  <nav class="anav" aria-label="Abyss pages"><a href="/new" class="only-new" aria-current="page">Send</a><a href="/new" class="only-sent hidden">Send</a>'
        '<a href="/album/">Albums</a><a href="/sent" class="only-new">Sent</a><a href="/sent" class="only-sent hidden" aria-current="page">Sent</a></nav>')
s = rep(s, '  <h1>Send it past the horizon</h1>', '  <h1 class="only-new">Share it</h1>\n  <h1 class="only-sent hidden">Sent</h1>')
s = rep(s, '<p class="lede" id="lede">', '<p class="lede only-new" id="lede">')
s = rep(s, '    <div class="card hidden" id="lib">',
        '    <div class="card" id="howCard">\n'
        '      <span class="label" id="howLabel">How</span>\n'
        '      <div class="howpick" id="how" role="radiogroup" aria-labelledby="howLabel"></div>\n'
        '      <div class="views hidden" id="viewsBox">\n'
        '        <span class="label" id="viewsLabel">Views<small>How many times the link opens. Then it is gone.</small></span>\n'
        '        <div class="stepper" role="group" aria-labelledby="viewsLabel"><button type="button" class="ghost" id="vMinus" aria-label="One view fewer">−</button>'
        '<output id="vCount" aria-live="polite">1</output><button type="button" class="ghost" id="vPlus" aria-label="One view more">+</button></div>\n'
        '      </div>\n    </div>\n'
        '    <div class="card hidden" id="lib">')
s = rep(s, '    <div class="card">\n      <span class="label" id="typeLabel">Link type</span>',
        '    <div class="card hidden" id="typeCard">   <!-- 2026-12-21: set by how.js (views stepper), never shown -->\n      <span class="label" id="typeLabel">Link type</span>')
s = rep(s, '    <div class="card">\n      <label for="to">', '    <div class="card only-view">\n      <label for="to">')
s = rep(s, '    <div class="card">\n      <label for="pin">', '    <div class="card only-view">\n      <label for="pin">')
s = rep(s, '<details class="card more" id="moreOpts">', '<details class="card more only-view" id="moreOpts">')
s = rep(s, '<p class="dim" id="honest">', '<p class="dim only-view" id="honest">')
s = rep(s, '  <section class="card" id="shares">',
        '  <section class="card only-sent hidden" id="directs">\n'
        '    <span class="label">Direct shares waiting<small>Their links can\'t be shown again: the key was only in the link.</small></span>\n'
        '    <p class="msg" id="directsMsg" aria-live="polite">Loading…</p>\n    <ul class="notes" id="directsList"></ul>\n  </section>\n\n'
        '  <section class="card only-sent hidden" id="shares">')
s = rep(s, '  <section class="card" id="notes" aria-live="polite">', '  <section class="card only-sent hidden" id="notes" aria-live="polite">')
s = rep(s, '  <p class="signout">', '  <p class="dim only-sent hidden"><a href="/shares">Older named items</a></p>\n  <p class="signout">')
s = rep(s, '<script src="/static/send.js"></script>',
        '<script src="/static/send.js"></script>\n<script src="/d/static/dsend.js"></script>\n<script src="/static/how.js"></script>')
open(p, "w").write(s)
print("ok")
