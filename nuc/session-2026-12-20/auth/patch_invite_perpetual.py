"""patch_invite_perpetual.py (2026-12-20, Jason: "I don't want their access to end in 40 days or anything. I just want
after they start access to keep it perpetual until I tell it").

auth register_finish: when an invite's passkey is saved, the account's end date and that passkey's expiry become 0
(never). A person on the people list (a real household member, like Robin Lee) also stops being a guest; a nameless
visitor guest keeps its limited pages but no end date. The invite's "days" now only limit how long an unused link
works. Jason still ends access by hand (/auth/owner, admin people).
admin people.html: the invite form says so.
Run in ~/build/auth-passkeys-restored on branch fix/invite-passkey-signin-20261220. Refuses to run twice."""
import pathlib

P = pathlib.Path("rust/auth/src/passkeys.rs")
s = P.read_text()
assert "PERPETUAL AFTER THEY START" not in s, "already patched"
anchor = """    // A hand-written entry (just a label, say) has no user handle yet.
    if Uuid::parse_str(&u.user_id).is_err() {
        u.user_id = user_id.to_string();
    }
    u.keys.push(StoredKey {"""
assert s.count(anchor) == 1
s = s.replace(anchor, """    // A hand-written entry (just a label, say) has no user handle yet.
    if Uuid::parse_str(&u.user_id).is_err() {
        u.user_id = user_id.to_string();
    }
    // PERPETUAL AFTER THEY START (2026-12-20, Jason: "after they start access ... keep it perpetual until I tell
    // it"). The invite's days only limit how long an unused link works; once its passkey is saved the account
    // and this passkey never end. Someone on the people list (a household member, like Robin Lee on 12-20) stops
    // being a guest; a nameless visitor stays a guest (limited pages) with no end date. Jason ends access by hand.
    let expires = if invite_code.is_some() {
        u.account_expires = 0;
        if crate::people(&state).iter().any(|p| p.email == email) {
            u.guest = false;
        }
        0
    } else {
        expires
    };
    u.keys.push(StoredKey {""")
P.write_text(s)

H = pathlib.Path("rust/admin/templates/people.html")
h = H.read_text()
old_label = '<label for="inv-days">Expires in</label>'
old_fine = """      <p class="fine" style="margin-top:.35rem">Any number of days, 1 to 365. A guest account
        always has an end date -- there's no "never expires" option by design.</p>"""
assert h.count(old_label) == 1 and h.count(old_fine) == 1
h = h.replace(old_label, '<label for="inv-days">Link works for</label>')
h = h.replace(old_fine, """      <p class="fine" style="margin-top:.35rem">Any number of days, 1 to 365. If they don't sign up by
        then, the link stops working. Once they sign up, their access has no end date until you end it.</p>""")
H.write_text(h)
print("patched passkeys.rs + people.html")
