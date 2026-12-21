"""Wire email sign-in links into the sandbox auth tree (~/sandbox/t-invite/rust/auth), 2026-12-02.

Each edit asserts its anchor appears exactly once, so a changed file stops the script instead of
patching the wrong place. Files keep their CRLF line endings.
"""
import pathlib
import shutil

A = pathlib.Path("/home/user/sandbox/t-invite/rust/auth")
NEW = pathlib.Path("/home/user/sandbox/t-invite/links")


def edit(rel, pairs):
    p = A / rel
    raw = p.read_bytes().decode()
    crlf = "\r\n" in raw
    t = raw.replace("\r\n", "\n")
    for old, new in pairs:
        assert t.count(old) == 1, f"{rel}: anchor found {t.count(old)}x: {old[:60]!r}"
        t = t.replace(old, new)
    p.write_bytes((t.replace("\n", "\r\n") if crlf else t).encode())
    print("edited", rel)


shutil.copy(NEW / "links.rs", A / "src/passkeys/links.rs")
shutil.copy(NEW / "link.html", A / "templates/link.html")

edit("src/passkeys.rs", [
    ("#[cfg(test)]\npub(crate) mod tests;",
     "/// Email sign-in links, the fallback when a device can't make a passkey (2026-12-02).\n"
     "pub(crate) mod links;\n\n#[cfg(test)]\npub(crate) mod tests;"),
    ("    guest_invite_lock: Mutex<()>,\n    pending:",
     "    guest_invite_lock: Mutex<()>,\n"
     "    /// email-links.json (links.rs). Taken AFTER guest_invite_lock when both are held.\n"
     "    link_lock: Mutex<()>,\n    pending:"),
    ("            guest_invite_lock: Mutex::new(()),\n",
     "            guest_invite_lock: Mutex::new(()),\n            link_lock: Mutex::new(()),\n"),
])

edit("src/main.rs", [
    ('        .route("/passkey/invite/start", post(passkeys::invite_start))\n',
     '        .route("/passkey/invite/start", post(passkeys::invite_start))\n'
     '        // Email sign-in links (passkeys/links.rs, 2026-12-02)\n'
     '        .route("/link", get(passkeys::links::link_page).post(passkeys::links::link_use))\n'
     '        .route("/link/send", post(passkeys::links::link_send))\n'
     '        .route("/invite/email", post(passkeys::links::invite_email))\n'),
])

edit("templates/signin.html", [
    ('      {% if passkeys %} &middot; <a href="recover">Lost your passkey device?</a>{% endif %}\n',
     '      {% if passkeys %} &middot; <a href="recover">Lost your passkey device?</a>\n'
     '      &middot; <a href="link?next={{ next_q }}">Email me a sign-in link</a>{% endif %}\n'),
])

edit("templates/invite.html", [
    ('      <p id="pk-msg" class="note" style="display:none"></p>\n',
     '      <p id="pk-msg" class="note" style="display:none"></p>\n'
     '      <!-- Shown by passkey.js when this device can\'t make a passkey (links.rs, 2026-12-02). -->\n'
     '      <p id="pk-email-offer" class="fine" style="display:none">\n'
     '        <a href="#" id="pk-email-show">Can\'t make a passkey? Use email instead</a></p>\n'
     '      <form id="pk-invite-email" class="stack" style="display:none">\n'
     '        <p class="sub">Type your email. We\'ll send a link that finishes setting you up and signs\n'
     '          you in. Next time, sign in by asking for a new link.</p>\n'
     '        <div>\n'
     '          <label for="inv-email">Your email</label>\n'
     '          <input id="inv-email" name="email" type="email" inputmode="email" autocomplete="email"\n'
     '                 autocapitalize="off" autocorrect="off" spellcheck="false" required>\n'
     '        </div>\n'
     '        <button class="btn main wide" type="submit">Email me a link</button>\n'
     '      </form>\n'),
])

edit("templates/passkey.js", [
    ("""    if (!supported) {
      say(msg, 'This browser cannot make passkeys. Try another device.', true);
      form.style.display = 'none';
      return;
    }""",
     """    // Email fallback (links.rs, 2026-12-02): offered when this device can't make a passkey.
    var eform = document.getElementById('pk-invite-email');
    var offer = document.getElementById('pk-email-offer');
    function showEmail(why) {
      if (!eform) { return; }
      form.style.display = 'none';
      if (offer) { offer.style.display = 'none'; }
      if (why) { say(msg, why, false); }
      eform.style.display = '';
    }
    if (offer) {
      document.getElementById('pk-email-show').addEventListener('click', function (ev) {
        ev.preventDefault(); showEmail('');
      });
    }
    if (eform) {
      eform.addEventListener('submit', function (ev) {
        ev.preventDefault();
        var addr = eform.elements['email'].value.trim();
        say(msg, 'Sending...', false);
        post('invite/email', { code: form.elements['code'].value, email: addr }).then(function (r) {
          if (!r.ok) { say(msg, r.body.error || 'That did not work. Try again.', true); return; }
          eform.style.display = 'none';
          say(msg, 'Check your email at ' + addr + '. Open the link on this device to finish. ' +
                   'It works once and expires in 15 minutes.', false);
        }).catch(function () { say(msg, 'That did not work. Try again.', true); });
      });
    }
    if (!supported) {
      showEmail('This browser cannot make passkeys, so use email instead.');
      return;
    }"""),
    ("""        if (made) { offerSignIn(made, ''); return; }
        if (e && e.plain) { say(msg, e.plain, true); }
        else if (cancelled(e)) { say(msg, 'Cancelled. Nothing was created.', false); }
        else { say(msg, 'That did not work. Nothing was created.', true); }""",
     """        if (made) { offerSignIn(made, ''); return; }
        if (e && e.plain) { say(msg, e.plain, true); }
        else if (cancelled(e)) { say(msg, 'Cancelled. Nothing was created.', false); }
        else { say(msg, 'That did not work. Nothing was created.', true); }
        if (offer) { offer.style.display = ''; }"""),
])
print("done")
