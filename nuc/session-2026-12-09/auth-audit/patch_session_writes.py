"""Audit 2026-12-09 fixes for the auth service (run on the NUC in ~/build/auth-passkeys-restored/rust/auth/src).

1. sessions.rs: one writer at a time for revoked-sessions.json, a temp name per write, a broken file is
   logged and never overwritten (revoke returns Err -> signout falls back to revoke_all).
2. devices.rs: one writer at a time for devices.json.
3. main.rs: GET /auth/logout from another site shows the confirm page instead of signing out.
Tests added for 1 and 3. Exits non-zero if any anchor text is missing.
"""
from pathlib import Path

def sub(path, old, new):
    p = Path(path)
    s = p.read_text()
    assert s.count(old) == 1, (path, old[:60])
    p.write_text(s.replace(old, new))

# ---- 1. sessions.rs
sub("sessions.rs", "use std::path::Path;\n", "use std::path::Path;\nuse std::sync::Mutex;\n")
sub("sessions.rs", """fn load(path: &Path) -> HashMap<String, u64> {
    std::fs::read(path)
        .ok()
        .and_then(|b| serde_json::from_slice(&b).ok())
        .unwrap_or_default()
}""", """fn load(path: &Path) -> HashMap<String, u64> {
    try_load(path).unwrap_or_else(|e| {
        // Audit 2026-12-09: this used to be silent. A broken file means signed-out sessions
        // work again, so say so loudly; revoke() refuses to overwrite it (see there).
        tracing::error!("revoked-sessions file unreadable ({e}): signed-out sessions are not refused until it is fixed");
        HashMap::new()
    })
}

/// The map, or an error when the file exists but cannot be read or parsed. A missing file is empty.
fn try_load(path: &Path) -> std::io::Result<HashMap<String, u64>> {
    match std::fs::read(path) {
        Ok(b) => serde_json::from_slice(&b).map_err(|e| std::io::Error::new(std::io::ErrorKind::InvalidData, e)),
        Err(e) if e.kind() == std::io::ErrorKind::NotFound => Ok(HashMap::new()),
        Err(e) => Err(e),
    }
}

/// One writer at a time (audit 2026-12-09). Without it two sign-outs at the same moment could
/// each read the old map and the second write dropped the first sid, so that browser stayed
/// signed in after "Signed out"; both also wrote the same temp file.
static WRITE: Mutex<()> = Mutex::new(());""")
sub("sessions.rs", """    let mut m = load(path);
    m.retain(|_, exp| *exp > now);
    m.insert(sid.to_string(), until);
    if let Some(p) = path.parent() {
        std::fs::create_dir_all(p)?;
    }
    let tmp = path.with_extension("tmp");""", """    let _g = WRITE.lock().unwrap_or_else(|e| e.into_inner());
    // A broken file is an error here, not an empty map: overwriting it would throw away every
    // earlier sign-out. The caller (signout) then revokes all of that person's sessions instead.
    let mut m = try_load(path)?;
    m.retain(|_, exp| *exp > now);
    m.insert(sid.to_string(), until);
    if let Some(p) = path.parent() {
        std::fs::create_dir_all(p)?;
    }
    let tmp = path.with_extension(format!("{}.tmp", &new_sid()[..8]));""")
sub("sessions.rs", """    // ---------------------------------------- end to end, real handlers (T1051)
""", """    /// Audit 2026-12-09: many sign-outs at once must all stick.
    #[test]
    fn concurrent_revokes_all_stick() {
        let dir = std::env::temp_dir().join(format!("sess-race-{}", new_sid()));
        let f = dir.join("revoked-sessions.json");
        let sids: Vec<String> = (0..32).map(|_| new_sid()).collect();
        std::thread::scope(|s| {
            for sid in &sids {
                let f = &f;
                s.spawn(move || revoke(f, sid, u64::MAX, 1).unwrap());
            }
        });
        for sid in &sids {
            assert!(is_revoked(&f, sid), "a concurrent sign-out was lost");
        }
        std::fs::remove_dir_all(&dir).ok();
    }

    /// Audit 2026-12-09: a broken file is never overwritten (that would forget every sign-out).
    #[test]
    fn broken_file_is_not_overwritten() {
        let dir = std::env::temp_dir().join(format!("sess-bad-{}", new_sid()));
        std::fs::create_dir_all(&dir).unwrap();
        let f = dir.join("revoked-sessions.json");
        std::fs::write(&f, b"{not json").unwrap();
        assert!(revoke(&f, "abc", 900, 1).is_err());
        assert_eq!(std::fs::read(&f).unwrap(), b"{not json");
        std::fs::remove_dir_all(&dir).ok();
    }

    // ---------------------------------------- end to end, real handlers (T1051)
""")

# ---- 2. devices.rs
sub("devices.rs", "use std::path::Path;\n", "use std::path::Path;\nuse std::sync::Mutex;\n")
sub("devices.rs", "fn load(path: &Path) -> HashMap<String, Device> {",
    "/// One writer at a time (audit 2026-12-09): two requests touching at once each read the old map,\n"
    "/// and the later write dropped the other's row (its Sign out then answered 404).\n"
    "static WRITE: Mutex<()> = Mutex::new(());\n\nfn load(path: &Path) -> HashMap<String, Device> {")
sub("devices.rs", """        return Ok(()); // a pre-sid cookie cannot be listed or signed out alone
    }
    let mut m = load(path);""", """        return Ok(()); // a pre-sid cookie cannot be listed or signed out alone
    }
    let _g = WRITE.lock().unwrap_or_else(|e| e.into_inner());
    let mut m = load(path);""")
sub("devices.rs", """pub fn forget(path: &Path, sid: &str) -> std::io::Result<()> {
    let mut m = load(path);""", """pub fn forget(path: &Path, sid: &str) -> std::io::Result<()> {
    let _g = WRITE.lock().unwrap_or_else(|e| e.into_inner());
    let mut m = load(path);""")

# ---- 3. main.rs
sub("main.rs", """pub(crate) async fn logout_page(State(state): State<Arc<AppState>>, headers: HeaderMap) -> Response {
    let _ = signout(State(state.clone()), headers).await;""", """pub(crate) async fn logout_page(State(state): State<Arc<AppState>>, headers: HeaderMap) -> Response {
    // Audit 2026-12-09: SameSite=Lax sends the cookie on a link from another site, so any page could
    // sign a visitor out by linking here. A typed address or our own link still signs out at once;
    // a link from another site gets the one-button confirm page (the POST /signout form).
    let cross = headers.get("sec-fetch-site").and_then(|v| v.to_str().ok()) == Some("cross-site");
    if cross {
        return signout_get().await;
    }
    let _ = signout(State(state.clone()), headers).await;""")

# test for 3, beside the existing logout test in passkeys/tests.rs
sub("passkeys/tests.rs", "pub(crate) fn hdrs(origin: Option<&str>, cookie: Option<&str>) -> HeaderMap {",
"""/// Audit 2026-12-09: /auth/logout opened from another site's link does not sign out.
#[tokio::test]
async fn logout_from_another_site_only_asks() {
    let dir = temp_dir("logout-cross");
    let st = app_state(&dir, false, false, true);
    let list = crate::people(&st);
    let p = common::people::find(&list, EMAIL).unwrap();
    let c = crate::make_cookie_value(&st, EMAIL, &p.hash, &crate::sessions::new_sid());
    let mut h = hdrs(None, Some(&format!("sso={c}")));
    h.insert("sec-fetch-site", "cross-site".parse().unwrap());
    let r = crate::logout_page(axum::extract::State(st.clone()), h).await;
    assert!(r.headers().get(header::SET_COOKIE).is_none(), "no cookie cleared");
    assert!(crate::read_cookie_value(&st, &c).is_some(), "still signed in");
    let mut h = hdrs(None, Some(&format!("sso={c}")));
    h.insert("sec-fetch-site", "none".parse().unwrap());
    crate::logout_page(axum::extract::State(st.clone()), h).await;
    assert!(crate::read_cookie_value(&st, &c).is_none(), "typed address signs out");
    std::fs::remove_dir_all(&dir).ok();
}

pub(crate) fn hdrs(origin: Option<&str>, cookie: Option<&str>) -> HeaderMap {""")
print("patched")
