//! =========================================================================
//!  One sign-in = one session id (sid), and sign-out ends that session
//!  everywhere it was copied (T1051, 2026-11-26).
//!
//!  THE BUG THIS FIXES. Seen live 2026-11-26 19:20 on Jason's phone (Chrome
//!  and Brave): /auth/signout answered HTTP 405 to a plain link (the route was
//!  POST only), and even a real POST only cleared the zapto cookie. The bridge
//!  (bridge.rs) gives every duckdns subdomain its OWN host-only cookie, so
//!  Abyss and the rest stayed signed in for up to the full session length
//!  (180 days). The only server-side kill was "sign out everywhere", which
//!  also ends every other device.
//!
//!  THE SHAPE. Each sign-in mints a random sid and stamps it into the signed
//!  cookie payload. The bridge copies the SAME sid into every subdomain cookie
//!  it mints for that browser. Sign-out writes the sid to a small revocation
//!  file; read_cookie_value() refuses any cookie carrying a revoked sid. So one
//!  sign-out ends that browser's main cookie and all its subdomain copies, and
//!  leaves the person's other devices alone.
//!
//!  OLD COOKIES (minted before this change) have no sid. Signing one of those
//!  out falls back to revoke_all for that person, once -- the only way to reach
//!  subdomain copies that carry no sid. Chosen over force-signing-out everyone
//!  at deploy time.
//! =========================================================================

use std::collections::HashMap;
use std::path::Path;

use rand::Rng;

/// A fresh random session id: 16 bytes from the OS generator, hex (32 chars).
/// Hex keeps it safe inside the `|`-separated cookie payload.
pub fn new_sid() -> String {
    let mut b = [0u8; 16];
    rand::rand_core::UnwrapErr(rand::rngs::SysRng).fill_bytes(&mut b);
    b.iter().map(|x| format!("{x:02x}")).collect()
}

/// Read the revoked-session map (sid -> unix time the cookie would have expired).
/// A missing or unreadable file is an empty map: nothing revoked.
fn load(path: &Path) -> HashMap<String, u64> {
    std::fs::read(path)
        .ok()
        .and_then(|b| serde_json::from_slice(&b).ok())
        .unwrap_or_default()
}

/// True when this sid was signed out. Read fresh on every check, like
/// revoked.json, so a sign-out takes effect on the very next request.
pub fn is_revoked(path: &Path, sid: &str) -> bool {
    !sid.is_empty() && load(path).contains_key(sid)
}

/// Mark one session as signed out until `until` (the cookie's own expiry; after
/// that the cookie is dead anyway, so the entry is pruned). Writes via a temp
/// file + rename so a crash never leaves half a file. Entries already past
/// their expiry at `now` are dropped here, which keeps the file small.
pub fn revoke(path: &Path, sid: &str, until: u64, now: u64) -> std::io::Result<()> {
    if sid.is_empty() {
        return Ok(());
    }
    let mut m = load(path);
    m.retain(|_, exp| *exp > now);
    m.insert(sid.to_string(), until);
    if let Some(p) = path.parent() {
        std::fs::create_dir_all(p)?;
    }
    let tmp = path.with_extension("tmp");
    std::fs::write(&tmp, serde_json::to_vec_pretty(&m).unwrap_or_default())?;
    std::fs::rename(&tmp, path)
}

/// `GET /auth/signout`: a one-button page. Sign-out itself stays a POST, so a
/// link or an image tag on another site cannot sign anyone out; this page just
/// makes the plain address work instead of answering 405 (the 11-26 bug).
pub fn signout_page() -> String {
    r#"<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Sign out</title>
<style>
:root{color-scheme:dark}
body{margin:0;min-height:100vh;display:grid;place-items:center;background:#0b0b12;color:#ece8f6;
font:16px/1.5 system-ui,-apple-system,Segoe UI,Roboto,sans-serif}
main{width:min(100% - 32px,420px);text-align:center}
h1{font-size:1.6rem;margin:0 0 .5rem}
p{color:#b9b3c9;margin:0 0 1.5rem}
button{font:inherit;font-weight:600;width:100%;min-height:48px;border:0;border-radius:999px;
background:#b388ff;color:#140c26;cursor:pointer}
a{color:#b9b3c9;display:inline-block;margin-top:1rem}
</style></head><body><main>
<h1>Sign out</h1>
<p>This ends your session in this browser, on every site of this home server.
Your other devices stay signed in.</p>
<form method="post" action="/auth/signout"><button type="submit">Sign out</button></form>
<a href="/auth/account">Cancel</a>
</main></body></html>"#
        .to_string()
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn sid_is_32_hex_and_unique() {
        let a = new_sid();
        let b = new_sid();
        assert_eq!(a.len(), 32);
        assert!(a.chars().all(|c| c.is_ascii_hexdigit()));
        assert_ne!(a, b);
    }

    #[test]
    fn revoke_then_check_and_prune() {
        let dir = std::env::temp_dir().join(format!("sess-test-{}", new_sid()));
        let f = dir.join("revoked-sessions.json");
        assert!(!is_revoked(&f, "abc"), "missing file means nothing revoked");
        revoke(&f, "old", 100, 50).unwrap();
        assert!(is_revoked(&f, "old"));
        // a later revoke at now=200 prunes "old" (expired at 100) and adds "new"
        revoke(&f, "new", 900, 200).unwrap();
        assert!(is_revoked(&f, "new"));
        assert!(!is_revoked(&f, "old"), "expired entries are pruned");
        assert!(!is_revoked(&f, ""), "an empty sid is never revoked");
        std::fs::remove_dir_all(&dir).ok();
    }

    // ---------------------------------------- end to end, real handlers (T1051)

    use crate::passkeys::tests::{app_state, hdrs, temp_dir, EMAIL};
    use axum::extract::{Query, State};
    use axum::http::{header, StatusCode};

    fn cookie_with(st: &crate::AppState, sid: &str) -> String {
        let list = crate::people(st);
        let p = common::people::find(&list, EMAIL).unwrap();
        crate::make_cookie_value(st, EMAIL, &p.hash, sid)
    }

    /// The 11-26 bug, end to end: sign out on the main site must also end the
    /// subdomain copy the bridge made, and must NOT end another device.
    #[tokio::test]
    async fn signout_ends_this_browser_everywhere_but_not_other_devices() {
        let dir = temp_dir("signout-sid");
        let st = app_state(&dir, false, false, true);

        // Main cookie for this browser, then walk it over the bridge to Abyss.
        let main = cookie_with(&st, &new_sid());
        let mut q = std::collections::HashMap::new();
        q.insert("next".into(), "https://abyss.home.example.net/album/".into());
        let r = crate::bridge::bridge(State(st.clone()), Query(q), hdrs(None, Some(&format!("sso={main}")))).await;
        let loc = r.headers()[header::LOCATION].to_str().unwrap().to_string();
        let code = loc.split("code=").nth(1).unwrap().split('&').next().unwrap().to_string();
        let mut q = std::collections::HashMap::new();
        q.insert("code".into(), code);
        q.insert("next".into(), "/album/".into());
        let mut h = hdrs(None, None);
        h.insert("X-Forwarded-Host", "abyss.home.example.net".parse().unwrap());
        let r = crate::bridge::redeem(State(st.clone()), Query(q), h).await;
        let set = r.headers()[header::SET_COOKIE].to_str().unwrap().to_string();
        let abyss = set.strip_prefix("sso=").unwrap().split(';').next().unwrap().to_string();
        // Not assert_ne!(abyss, main): minted in the same second with the same
        // sid, the two values are byte-identical (first run 11-26 failed on it).
        assert_eq!(
            crate::read_session(&st, &abyss).unwrap().sid,
            crate::read_session(&st, &main).unwrap().sid,
            "the bridge must copy the sid"
        );

        let other_device = cookie_with(&st, &new_sid());

        let r = crate::signout(State(st.clone()), hdrs(None, Some(&format!("sso={main}")))).await;
        assert!(r.status().is_redirection());
        assert!(crate::read_cookie_value(&st, &main).is_none(), "main cookie ended");
        assert!(crate::read_cookie_value(&st, &abyss).is_none(), "Abyss copy ended too");
        assert!(crate::read_cookie_value(&st, &other_device).is_some(), "other device untouched");
        std::fs::remove_dir_all(&dir).ok();
    }

    /// A cookie from before sids existed cannot name its subdomain copies, so
    /// its sign-out falls back to "everywhere" for that person.
    #[tokio::test]
    async fn signout_of_an_old_cookie_revokes_all() {
        let dir = temp_dir("signout-old");
        let st = app_state(&dir, false, false, true);
        let old = cookie_with(&st, "");
        assert!(crate::read_cookie_value(&st, &old).is_some());
        crate::signout(State(st.clone()), hdrs(None, Some(&format!("sso={old}")))).await;
        assert!(crate::revoked_at(&st, EMAIL) > 0, "revoke_all ran");
        std::fs::remove_dir_all(&dir).ok();
    }

    /// GET used to answer 405 (what Jason hit 11-26); now it is the confirm page.
    #[tokio::test]
    async fn get_signout_is_a_page_with_a_post_form() {
        let r = crate::signout_get().await;
        assert_eq!(r.status(), StatusCode::OK);
        let body = axum::body::to_bytes(r.into_body(), 1 << 16).await.unwrap();
        let html = String::from_utf8(body.to_vec()).unwrap();
        assert!(html.contains(r#"method="post" action="/auth/signout""#));
    }
}
