"""patch_invite_signin.py (2026-12-20): ticket P2-OPS-invite-page-after-passkey-setup-sign.

Bug (auth log 12-20 04:30Z): an invite saved Robin Lee's passkey, then 8 passkey sign-ins were refused "no usable
password on the account" -- login_finish requires has_password && !must_change, and his account had a
password Jason chose (must_change) / none. Fix:
  1. register_finish: after an INVITE enrolment, an account with no usable password gets a random one nobody knows
     (must_change cleared). The passkey just saved then signs in; a temporary password handed out stops working;
     "Forgot your password" still sets a real one later.
  2. passkey.js: after setup, land on /home (his start page) instead of "/".
  3. invite.html: tell them the address for next time.
usage: python3 patch_invite_signin.py RUST_DIR   (each replacement must match exactly once)
"""
import pathlib, sys

root = pathlib.Path(sys.argv[1]) / "auth"
EDITS = {
    "src/passkeys.rs": [(
        """    // GUESTS NEVER GET THIS. A guest invite's "email" is a synthetic""",
        """    // INVITE ON AN ACCOUNT WITH NO USABLE PASSWORD (2026-12-20, Jason; Robin Lee's 12-20 sign-in). login_finish
    // refuses a passkey unless the account has a password and is not flagged must_change (sessions are stamped
    // with the password fingerprint), so the passkey this invite just saved could not sign in: 8 refusals in a
    // row. The invite link was the proof of who this is, so the password Jason chose for them (or none) is
    // replaced by a random one nobody knows. The passkey then signs in at once; "Forgot your password" still
    // sets a real one. Synthetic guest accounts (not in people.json) are untouched.
    if invite_code.is_some() {
        let mut list = crate::people(&state);
        if let Some(p) = list.iter_mut().find(|p| p.email == email) {
            if !p.has_password() || p.must_change {
                match common::people::hash_password(&random_hex(32)) {
                    Ok(h) => {
                        p.hash = h;
                        p.must_change = false;
                        match common::people::write(&state.people_file, &list) {
                            Ok(()) => tracing::info!(email = %email,
                                "invite passkey: unusable password replaced by an unknown one"),
                            Err(e) => tracing::error!(email = %email,
                                "invite passkey: could not write the people file: {e}"),
                        }
                    }
                    Err(_) => tracing::error!(email = %email, "invite passkey: could not make a password"),
                }
            }
        }
    }
    // GUESTS NEVER GET THIS. A guest invite's "email" is a synthetic"""),
    ],
    "templates/passkey.js": [(
        """            next: '/',""",
        """            next: '/home',   // 12-20: straight to their start page after setup (was the bare site root)"""),
    ],
    "templates/invite.html": [(
        """      <p id="pk-msg" class="note" style="display:none"></p>""",
        """      <p class="fine">After this, your site is <strong>example.com/home</strong>. Open it any time and
        sign in with your fingerprint, face or PIN.</p>
      <p id="pk-msg" class="note" style="display:none"></p>"""),
    ],
}
for rel, reps in EDITS.items():
    f = root / rel
    t = f.read_text(encoding="utf-8")
    for old, new in reps:
        n = t.count(old)
        assert n == 1, f"{rel}: expected 1 match, found {n}: {old[:60]!r}"
        t = t.replace(old, new)
    f.write_text(t, encoding="utf-8")
    print("patched", rel)
