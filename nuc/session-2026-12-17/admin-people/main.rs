//! The admin — upload JSON data files without rebuilding anything.
//!
//! WHAT IT IS FOR
//! Ms Pat's location data, and whatever `/mama` and `/casey` need, live in JSON
//! files that those apps read. This lets you replace one of those files from a
//! browser: you build the JSON however you like (an API, a script, by hand),
//! upload it here, and the site is using it seconds later. No rebuild, no
//! `docker compose up`, no editing files over the device bridge.
//!
//! WHY IT IS ITS OWN CONTAINER RATHER THAN A ROUTE ON `landing`
//! This is the only thing in the stack that can WRITE site data. Keeping it
//! separate means the public landing page — the thing scanners actually hit —
//! has no write capability at all, not even a disabled one. If landing is ever
//! compromised, it still cannot change what Ms Pat's site says.
//!
//! HOW IT IS PROTECTED, AND WHAT THAT IS AND IS NOT WORTH
//!   * A password, stored as an argon2 hash. The .env holds the hash, never
//!     the password.
//!   * Failed attempts are counted and lock the door with growing delays.
//!   * Sessions expire twice over: on idle, and absolutely.
//!   * SameSite=Strict cookies plus a CSRF token on every write.
//!   * Uploads may only land on an allowlisted filename. There is no path the
//!     browser can influence, so `../../.env` is not expressible.
//!   * Every overwrite keeps a timestamped backup first.
//!
//! THE HONEST LIMITATION: the lockout is GLOBAL, not per-visitor.
//! Docker Desktop on Windows NATs every connection, so the real client IP never
//! reaches this process — the Caddyfile documents this and warns against
//! building anything that depends on it. Per-IP limiting would therefore be a
//! lie: it would count every attacker on earth as the same visitor anyway.
//! Global counting is the honest version of the same protection, and the cost
//! is real: someone hammering the login can lock YOU out for up to 15 minutes.
//! Restarting the container clears it instantly. For a one-person admin that
//! trade is worth it; for a multi-user system it would not be.

use std::collections::HashMap;
use std::path::{Path, PathBuf};
use std::sync::{Arc, Mutex};
use std::time::{Duration, Instant};

use hmac::{Hmac, KeyInit, Mac};
use sha2::Sha256;

use argon2::password_hash::{phc::PasswordHash, PasswordHasher, PasswordVerifier};
use argon2::Argon2;
use askama::Template;
use axum::{
    extract::State,
    http::{header, HeaderMap, StatusCode},
    response::{Html, IntoResponse, Redirect, Response},
    routing::{get, post},
    Router,
};
use rand::rngs::SysRng;
use rand::rand_core::UnwrapErr;
use rand::Rng;

// -----------------------------------------------------------------------------
//  Where this app is mounted, and why every link is absolute
//
//  THE BUG THIS EXISTS TO KILL. Caddy strips the prefix before proxying, so the
//  app sees "/people" while the browser sees "/admin/people". Relative links
//  looked like the tidy answer to that -- the app need not know where it lives.
//  They are not, and the failure is nasty:
//
//      GET  /admin/people          form action "people/add"  -> /admin/people/add   OK
//      POST /admin/people/add      renders the page again, browser URL is now
//                                  /admin/people/add
//      the SAME form's action "people/password" now resolves against
//      /admin/people/  ->          /admin/people/people/password        404
//
//  So the first submit works and the second 404s, which reads as "special
//  characters broke it" rather than "the URL doubled". Two fixes, both applied,
//  because either alone leaves a way back in:
//
//    1. Every link and form action is ABSOLUTE, built from this prefix. There
//       is no relative resolution left to get wrong.
//    2. Every POST redirects to its page instead of rendering it (below), so
//       the browser's URL is always the canonical one and a refresh does not
//       re-submit the form.
//
//  The prefix comes from Caddy (X-Forwarded-Prefix) so that changing ADMIN_PATH
//  moves the app without the app being rebuilt. The env var is the fallback for
//  running it directly, and "/admin" the fallback for that.
// -----------------------------------------------------------------------------

fn base_path(headers: &HeaderMap) -> String {
    let raw = headers
        .get("X-Forwarded-Prefix")
        .and_then(|v| v.to_str().ok())
        .map(|s| s.to_string())
        .unwrap_or_else(|| common::env_or("ADMIN_PATH", "/admin"));
    let trimmed = raw.trim().trim_end_matches('/');
    if trimmed.is_empty() {
        String::new()
    } else if trimmed.starts_with('/') {
        trimmed.to_string()
    } else {
        format!("/{trimmed}")
    }
}

// -----------------------------------------------------------------------------
//  Sessions
// -----------------------------------------------------------------------------

struct Session {
    csrf: String,
    created: Instant,
    last_seen: Instant,
}

/// The failed-login gate. See the honest limitation in the module docs above.
struct Gate {
    fails: u32,
    locked_until: Option<Instant>,
}

impl Gate {
    /// How long the door stays shut after `fails` failures.
    ///
    /// Nothing happens for the first few — fat fingers are not an attack. After
    /// that it doubles, because the only thing that makes a slow guess
    /// worthwhile is being allowed to try often.
    fn lockout(fails: u32) -> Option<Duration> {
        match fails {
            0..=4 => None,
            5..=6 => Some(Duration::from_secs(60)),
            7..=8 => Some(Duration::from_secs(300)),
            _ => Some(Duration::from_secs(900)),
        }
    }
}

struct AppState {
    password_hash: String,
    /// The sign-in allowlist, shared with the auth service through ai-stack\site-data (was www\Admin).
    ///
    /// The auth service re-reads this on EVERY check, so adding or removing
    /// somebody here takes effect on their next request - including cutting
    /// off a six-month session that is already live. That is what makes a long
    /// session safe to hand out in the first place.
    people_file: PathBuf,
    /// Invite codes and who has redeemed one. Lives beside people.json in the
    /// auth service's data directory, and is read fresh on every request for
    /// the same reason people.json is: switching a code off has to take effect
    /// on the next redemption, not on the next restart.
    trials_file: PathBuf,
    /// Guest invites this console has minted -- see common::guest_invite.
    /// Lives beside people.json/trials.json in the auth service's data dir.
    guest_invites_file: PathBuf,
    /// The auth service's own passkeys.json. Admin does not know that
    /// file's Rust type (it lives in the auth binary and pulls in
    /// webauthn-rs, which this binary has no reason to depend on) -- see
    /// `patch_guest_entry` below for why this is read and written as plain
    /// JSON instead, touching only the handful of top-level fields an
    /// invite needs to set.
    auth_passkeys_file: PathBuf,
    /// The public base URL guests' invite links are built from, e.g.
    /// https://example.org/auth -- same idea as auth's own
    /// AUTH_PASSKEY_LINK_BASE.
    invite_link_base: String,
    /// The auth service's revocation list: email -> "everything issued for
    /// this person before T is void". Written from here so that signing
    /// somebody out does not need an API between the two containers -- auth
    /// re-reads this file on every token check, exactly as it re-reads
    /// people.json.
    auth_revoked_file: PathBuf,
    data_dir: PathBuf,
    backup_dir: PathBuf,
    cookie_secure: bool,
    idle_timeout: Duration,
    absolute_timeout: Duration,
    max_upload: usize,
    sessions: Mutex<HashMap<String, Session>>,
    /// Signs the session cookie. See "The signed session cookie" below.
    ///
    /// IT IS THE PASSWORD HASH, not a separate secret, and that is the whole
    /// trick. The hash is already secret, already stable across restarts,
    /// already in .env, and already the thing that changes when you change the
    /// admin password -- so using it as the signing key means a password
    /// change invalidates every outstanding cookie for free, and there is no
    /// second secret to generate, store, or forget to set.
    secret: Vec<u8>,
    /// One unix timestamp. Any cookie issued before it is refused.
    ///
    /// This is what makes Sign out mean something once sessions live in the
    /// cookie rather than in memory: dropping the map entry no longer helps,
    /// because the cookie can rebuild it. Writing the current time here does.
    revoke_file: PathBuf,
    gate: Mutex<Gate>,
    /// One pending message per session, for Post/Redirect/Get. See set_flash.
    flash: Mutex<HashMap<String, (String, bool)>>,
    /// YOUR OWN addresses. Protected from the two mistakes that are easy to
    /// make on a page full of Remove buttons and impossible to undo from a
    /// phone: removing yourself, and being locked out of your own sites.
    owners: Vec<String>,

    // -------------------------------------------------------------------------
    //  The picture backlog page -- see PicturesTemplate / pictures_page below.
    //  Talks to Kitchen and kb over the internal Docker network (their
    //  container hostname, never the public domain) and to Ollama/imagine
    //  for the GPU control.
    // -------------------------------------------------------------------------
    http: reqwest::Client,
    kitchen_url: String,
    kitchen_secret: String,
    kb_url: String,
    kb_secret: String,
    ollama_url: String,
    imagine_url: String,
    /// Where approved items are recorded, so they stay off the list once
    /// you're done with them. Same shape as everything else here: a plain
    /// JSON file under data_dir, read fresh on every load.
    approved_file: PathBuf,
}

fn is_owner(state: &AppState, email: &str) -> bool {
    let e = common::people::normalise(email);
    state.owners.iter().any(|o| o == &e)
}


// -----------------------------------------------------------------------------
//  Flash messages
//
//  Post/Redirect/Get needs somewhere to put "that worked" between the POST and
//  the GET it redirects to. Kept in memory, keyed by session token, and taken
//  out on read - so it shows exactly once and never survives a restart, which
//  is the correct lifetime for a sentence about something that just happened.
//
//  NOT a query parameter. The message names files and email addresses, and a
//  URL is the one place text reliably ends up in a log, a bookmark and a
//  referrer header.
// -----------------------------------------------------------------------------

/// Leave a message and send the browser to the page that shows it.
///
/// This is the Post/Redirect/Get half of the fix described at base_path: the
/// browser ends up on the canonical URL, so the next form on that page resolves
/// against the right thing, and a refresh re-runs a GET rather than re-posting
/// the form.
/// Same shape as render_people, but flashes and redirects instead.
/// Keeping the argument order identical is what made converting every call
/// site a search-and-replace rather than a chance to get one of them wrong.
fn flash_people(state: &AppState, base: &str, token: &str, msg: &str, ok: bool) -> Response {
    flash_to(state, token, msg, ok, &format!("{base}/people"))
}

fn flash_to(state: &AppState, token: &str, msg: &str, ok: bool, to: &str) -> Response {
    set_flash(state, token, msg, ok);
    Redirect::to(to).into_response()
}

fn set_flash(state: &AppState, token: &str, msg: &str, ok: bool) {
    if let Ok(mut f) = state.flash.lock() {
        f.insert(token.to_string(), (msg.to_string(), ok));
    }
}

fn take_flash(state: &AppState, token: &str) -> (String, bool) {
    state
        .flash
        .lock()
        .ok()
        .and_then(|mut f| f.remove(token))
        .unwrap_or_else(|| (String::new(), true))
}

fn random_token() -> String {
    let mut bytes = [0u8; 32];
    UnwrapErr(SysRng).fill_bytes(&mut bytes);
    bytes.iter().map(|b| format!("{b:02x}")).collect()
}

// -----------------------------------------------------------------------------
//  Templates
// -----------------------------------------------------------------------------

#[derive(Template)]
#[template(path = "login.html")]
struct LoginTemplate {
    base: String,

    error: String,
    year: i32,
}

#[derive(Template)]
#[template(path = "people.html")]
struct PeopleTemplate {
    base: String,

    csrf: String,
    flash: String,
    flash_ok: bool,
    people: Vec<PersonView>,
    /// Every app, each starting at "none" -- the fresh "Which pages" control
    /// for the "Invite a guest" form, same AppCheck shape the per-person
    /// control already uses (so the same {{ a.name }}/{{ a.level }} template
    /// loop and the same apps_from_levels parser both work unchanged).
    fresh_app_checks: Vec<AppCheck>,
    /// The looks a start page can wear, from common::people::THEMES.
    themes: Vec<ThemeChoice>,
    /// The shortest password the form will take. Rendered rather than written
    /// into the HTML by hand, so the number on screen cannot disagree with the
    /// number enforced.
    min: usize,
    year: i32,
}

/// One row of the People page. Deliberately does NOT carry the hash: a template
/// cannot print what it was never given.
struct PersonView {
    email: String,
    has_password: bool,
    must_change: bool,
    /// One of your own addresses. Shown as a badge and refused a Remove button.
    owner: bool,
    /// One row per app on the toggle -- whether this person can currently
    /// reach it, all true when Person::apps was empty (unrestricted). Built
    /// here, not in the template, so the template stays a plain loop with no
    /// membership-testing logic of its own to get subtly wrong.
    app_checks: Vec<AppCheck>,
    /// Which look their start page currently wears, for preselecting the
    /// dropdown. Empty means the plain one.
    theme: String,
    /// What to call them on their own page; empty means the address stem.
    name: String,
    /// How many of app_checks are currently allowed, for the "(3/4)" count
    /// on the summary -- computed here for the same reason as app_checks.
    apps_allowed: usize,
    /// "never", or how long ago this person was last signed out of
    /// everything. Stated rather than left blank: "never" is a fact worth
    /// seeing next to a button that changes it.
    signed_out: String,
    /// Non-empty when they ALSO hold a trial. Somebody who redeemed a code
    /// before being given an account keeps that row, and without this it
    /// reads on the Trials page as a second identity rather than as a
    /// leftover their account already overrides.
    trial: String,
    /// From the auth service's own passkeys.json (not people.json -- see
    /// guest_emails below for why this is read separately). Used ONLY to
    /// hide the synthetic placeholder email on a guest's row in the
    /// template; it changes nothing about what that row can do.
    guest: bool,
    /// What to show as this person's identifier on the People page. For
    /// guests this is their label; for regular users it is p.name when
    /// set, else the stem of the email address (before '@'). The raw email
    /// is deliberately NOT shown in the accounts list -- only the owner
    /// sees their own email via the "you" badge.
    display_name: String,
    /// Registered passkeys pulled from the auth service's passkeys.json.
    /// Empty means no passkey yet (they cannot sign in with one).
    passkeys: Vec<KeyView>,
    /// "YYYY-MM-DD" when a guest account ends; empty for regular users.
    account_expires_label: String,
    /// "Invited YYYY-MM-DD[, redeemed YYYY-MM-DD]" for guest accounts;
    /// empty for regular users or when no matching invite record exists.
    invited_label: String,
}

/// Which people.json emails belong to a guest account, read once from the
/// auth service's passkeys.json rather than per-row -- see
/// patch_new_guest_entry's own doc comment for why this binary reads that
/// file as plain JSON instead of the typed UserKeys struct it has no
/// business depending on. Any problem reading the file means "no guests
/// found," which only means the email column is NOT hidden anywhere -- the
/// safe direction to fail, since this is cosmetic, not access control.
fn guest_emails(path: &std::path::Path) -> std::collections::HashSet<String> {
    let Ok(text) = std::fs::read_to_string(path) else {
        return std::collections::HashSet::new();
    };
    let Ok(v) = serde_json::from_str::<serde_json::Value>(&text) else {
        return std::collections::HashSet::new();
    };
    v["users"]
        .as_array()
        .map(|users| {
            users
                .iter()
                .filter(|u| u["guest"].as_bool().unwrap_or(false))
                .filter_map(|u| u["email"].as_str().map(str::to_string))
                .collect()
        })
        .unwrap_or_default()
}

/// Format a Unix timestamp as "YYYY-MM-DD". Returns empty string for 0.
/// Uses the `time` crate already in scope (workspace dep).
fn unix_date(ts: u64) -> String {
    if ts == 0 {
        return String::new();
    }
    use time::OffsetDateTime;
    let dt = OffsetDateTime::from_unix_timestamp(ts as i64)
        .unwrap_or(OffsetDateTime::UNIX_EPOCH);
    format!("{:04}-{:02}-{:02}", dt.year(), dt.month() as u8, dt.day())
}

/// Per-user passkey data read from the auth service's passkeys.json.
/// Same raw-JSON approach as guest_emails() -- admin has no business
/// depending on auth's typed structs, and a parse failure returns an
/// empty map (safe direction: missing passkey info is cosmetic, not
/// access-control).
fn passkey_info_map(path: &std::path::Path) -> HashMap<String, (Vec<KeyView>, u64)> {
    let Ok(text) = std::fs::read_to_string(path) else {
        return HashMap::new();
    };
    let Ok(v) = serde_json::from_str::<serde_json::Value>(&text) else {
        return HashMap::new();
    };
    let Some(users) = v["users"].as_array() else {
        return HashMap::new();
    };
    let mut map = HashMap::new();
    for u in users {
        let Some(email) = u["email"].as_str() else { continue };
        let account_expires = u["account_expires"].as_u64().unwrap_or(0);
        let keys: Vec<KeyView> = u["keys"]
            .as_array()
            .map(|ks| {
                ks.iter()
                    .filter_map(|k| {
                        let id = k["id"].as_str()?.to_string();
                        let name = k["name"].as_str().unwrap_or("unnamed").to_string();
                        let expires = k["expires"].as_u64().unwrap_or(0);
                        Some(KeyView { id, name, expires_label: unix_date(expires) })
                    })
                    .collect()
            })
            .unwrap_or_default();
        map.insert(email.to_string(), (keys, account_expires));
    }
    map
}

/// Per-guest invite record from guest_invites.json, keyed by target_email.
/// Returns a formatted string like "Invited 2026-10-29" or
/// "Invited 2026-10-29, redeemed 2026-10-29". Empty map on any read error.
fn invite_info_map(path: &std::path::Path) -> HashMap<String, String> {
    let store = common::guest_invite::read(path);
    store
        .invites
        .iter()
        .map(|inv| {
            let mut label = format!("Invited {}", unix_date(inv.created));
            if inv.redeemed {
                label.push_str(&format!(", redeemed {}", unix_date(inv.redeemed_at)));
            }
            (inv.target_email.clone(), label)
        })
        .collect()
}

struct AppCheck {
    name: &'static str,
    allowed: bool,
    /// "none", "view" or "full" -- preselects the dropdown.
    level: String,
}

/// One option in the start-page look dropdown. Built here rather than in the
/// template so the template stays a plain loop -- same reasoning as AppCheck.
struct ThemeChoice {
    key: &'static str,
    label: &'static str,
    blurb: &'static str,
}

/// One passkey row on the People page -- id for the revoke form, display
/// name, and expiry label (empty for a lasting passkey, "YYYY-MM-DD" for a
/// loaner that will stop working on that date).
#[derive(Clone)]
struct KeyView {
    id: String,
    name: String,
    /// Empty string means the passkey never expires (lasting). "YYYY-MM-DD"
    /// means it is a loaner that stops working on that date.
    expires_label: String,
}

// -----------------------------------------------------------------------------
//  Cookie helpers
// -----------------------------------------------------------------------------

const COOKIE: &str = "admin_session";

fn session_cookie(token: &str, secure: bool, max_age: u64) -> String {
    // HttpOnly  - JavaScript cannot read it, so an XSS bug cannot steal it.
    // SameSite=Strict - the browser refuses to send this cookie on a request
    //                   started by another site, which is what stops CSRF at
    //                   the door. The CSRF token below is the second lock.
    // Secure    - never sent over plain http. Off only for local testing.
    let mut c = format!("{COOKIE}={token}; HttpOnly; SameSite=Strict; Path=/; Max-Age={max_age}");
    if secure {
        c.push_str("; Secure");
    }
    c
}

fn clear_cookie(secure: bool) -> String {
    let mut c = format!("{COOKIE}=; HttpOnly; SameSite=Strict; Path=/; Max-Age=0");
    if secure {
        c.push_str("; Secure");
    }
    c
}

// -----------------------------------------------------------------------------
//  The signed session cookie
//
//  WHY THIS EXISTS
//  ---------------
//  Sessions used to live only in a HashMap in this process. That is fine until
//  the process stops, and this process stops often: every `docker compose
//  build admin`, every `update.cmd`, every restart of the stack. Each one
//  silently signed you out of the admin, which is the page you were most
//  likely in the middle of using when you rebuilt something.
//
//  Now the cookie carries enough to rebuild the session, signed so it cannot
//  be forged. The map is still there and still does the work -- it is what
//  enforces the idle timeout -- but it is now a CACHE of something the cookie
//  can reconstruct, rather than the only copy.
//
//  WHAT IS IN IT:   <hex(issued|csrf)>.<hmac>
//
//  The CSRF token rides inside the signed payload rather than being looked up
//  server-side, so a rehydrated session has the same CSRF token it had before
//  the restart -- otherwise every form open in a tab would fail its check
//  after a rebuild, which is a confusing way to be told the server bounced.
//
//  THREE THINGS END A SESSION, and all three survive a restart:
//    * the absolute timeout, from `issued` in the payload
//    * changing the admin password, because the hash IS the signing key
//    * Sign out, via the revoke file -- see revoked_at() below
//
//  The idle timeout is the one thing that does NOT survive, by construction:
//  it lives in the map, so a restart resets everyone to "just seen". That is
//  the honest trade for not writing session state to disk, and it is the
//  weakest of the four because the absolute timeout still caps the session at
//  ADMIN_SESSION_HOURS regardless.
// -----------------------------------------------------------------------------

type HmacSha256 = Hmac<Sha256>;

fn unix_now() -> u64 {
    std::time::SystemTime::now()
        .duration_since(std::time::UNIX_EPOCH)
        .map(|d| d.as_secs())
        .unwrap_or(0)
}

fn hex(bytes: &[u8]) -> String {
    bytes.iter().map(|b| format!("{b:02x}")).collect()
}

fn unhex(s: &str) -> Option<Vec<u8>> {
    if s.len() % 2 != 0 {
        return None;
    }
    (0..s.len())
        .step_by(2)
        .map(|i| u8::from_str_radix(&s[i..i + 2], 16).ok())
        .collect()
}

/// Compare without leaking where two strings first differ.
fn constant_time_eq(a: &[u8], b: &[u8]) -> bool {
    if a.len() != b.len() {
        return false;
    }
    let mut diff = 0u8;
    for (x, y) in a.iter().zip(b.iter()) {
        diff |= x ^ y;
    }
    diff == 0
}

fn sign(state: &AppState, payload: &str) -> String {
    let mut mac = HmacSha256::new_from_slice(&state.secret).expect("hmac accepts any key length");
    mac.update(payload.as_bytes());
    hex(&mac.finalize().into_bytes())
}

fn mint_token(state: &AppState, csrf: &str) -> String {
    let payload = hex(format!("{}|{}", unix_now(), csrf).as_bytes());
    let sig = sign(state, &payload);
    format!("{payload}.{sig}")
}

/// (issued, csrf) if the cookie is genuine, unexpired and not signed out.
fn read_token(state: &AppState, raw: &str) -> Option<(u64, String)> {
    let (payload, sig) = raw.split_once('.')?;

    // Verify BEFORE parsing. Anything else means acting on attacker-controlled
    // bytes, however briefly.
    let expected = sign(state, payload);
    if !constant_time_eq(expected.as_bytes(), sig.as_bytes()) {
        return None;
    }

    let decoded = String::from_utf8(unhex(payload)?).ok()?;
    let (issued, csrf) = decoded.split_once('|')?;
    let issued: u64 = issued.parse().ok()?;

    let now = unix_now();
    if now.saturating_sub(issued) >= state.absolute_timeout.as_secs() {
        return None;
    }
    if issued < revoked_at(state) {
        return None;
    }
    Some((issued, csrf.to_string()))
}

/// The moment Sign out was last pressed. 0 if it never has been.
///
/// A whole file for one number, and it is worth it. Without it, Sign out can
/// only forget the session on THIS side -- and the cookie in the browser can
/// rebuild it on the next request, so the button would do nothing at all. A
/// missing or unreadable file reads as 0, which fails OPEN. That is the right
/// way round here: the alternative locks you out of your own admin because a
/// file went missing, and Sign out on a single-person admin is a convenience
/// rather than the thing standing between an attacker and the door.
fn revoked_at(state: &AppState) -> u64 {
    std::fs::read_to_string(&state.revoke_file)
        .ok()
        .and_then(|s| s.trim().parse().ok())
        .unwrap_or(0)
}

fn revoke_all(state: &AppState) {
    if let Some(dir) = state.revoke_file.parent() {
        std::fs::create_dir_all(dir).ok();
    }
    if let Err(e) = std::fs::write(&state.revoke_file, unix_now().to_string()) {
        // Not fatal, but say so loudly: it means Sign out did not stick, and
        // silently pretending it did would be worse than a log line.
        tracing::warn!(error = %e, path = %state.revoke_file.display(),
                       "admin: could not write the revoke file - sign out will not hold");
    }
}

fn cookie_value(headers: &HeaderMap) -> Option<String> {
    let raw = headers.get(header::COOKIE)?.to_str().ok()?;
    for part in raw.split(';') {
        let part = part.trim();
        if let Some(v) = part.strip_prefix(&format!("{COOKIE}=")) {
            if !v.is_empty() {
                return Some(v.to_string());
            }
        }
    }
    None
}

/// Returns the session's CSRF token if the request carries a live session.
///
/// Also does the expiry sweep: an expired session is removed here rather than
/// left to linger, so "logged out" is a fact about the server's memory and not
/// just about what the browser was told.
/// The session's token AND its CSRF value.
///
/// The token is what the flash is filed under, so a redirect can find the
/// message the POST left for it.
fn touch_session_full(state: &AppState, headers: &HeaderMap) -> Option<(String, String)> {
    let token = cookie_value(headers)?;
    let csrf = touch_session(state, headers)?;
    Some((token, csrf))
}

fn touch_session(state: &AppState, headers: &HeaderMap) -> Option<String> {
    let token = cookie_value(headers)?;

    // THE COOKIE IS CHECKED FIRST, ALWAYS.
    //
    // It would be faster to look in the map and only verify on a miss, and it
    // would also be wrong: a signed-out or expired cookie whose entry happens
    // to still be in the map would be honoured. The signature, the absolute
    // timeout and the sign-out check are the real gate; the map only adds the
    // idle timeout on top.
    let (issued, csrf) = read_token(state, &token)?;

    let mut sessions = state.sessions.lock().ok()?;
    let now = Instant::now();

    // Sweep everything that has aged out, not only the one being looked up.
    sessions.retain(|_, s| {
        now.duration_since(s.last_seen) < state.idle_timeout
            && now.duration_since(s.created) < state.absolute_timeout
    });

    if let Some(s) = sessions.get_mut(&token) {
        s.last_seen = now;
        return Some(s.csrf.clone());
    }

    // Not in the map, but the cookie is good: this process restarted under a
    // browser that was already signed in. Rebuild the entry rather than
    // sending them to a login page they do not need.
    //
    // `created` is wound back to when the cookie was actually issued, so the
    // absolute timeout counts from the real sign-in rather than restarting at
    // every rebuild -- otherwise ADMIN_SESSION_HOURS would be trivially
    // extended by anyone who could make this container restart.
    let age = Duration::from_secs(unix_now().saturating_sub(issued));
    sessions.insert(
        token.clone(),
        Session {
            csrf: csrf.clone(),
            created: now.checked_sub(age).unwrap_or(now),
            last_seen: now,
        },
    );
    Some(csrf)
}

// -----------------------------------------------------------------------------
//  Handlers
// -----------------------------------------------------------------------------

/// The endpoint Caddy's forward_auth calls before proxying /admin/tables.
///
/// WHY THE TABLES EDITOR HAS NO PASSWORD OF ITS OWN. It is a Streamlit app, and
/// giving it a second password would mean a second thing to get right, a second
/// thing to forget, and a second login page that looks nothing like this one.
/// Instead Caddy asks here first: 2xx and it proxies, anything else and the
/// visitor gets whatever this returns, which is a redirect to the admin's own
/// sign-in. So the argon2 password on this service is the only door, and the
/// editor cannot be reached without having already come through it.
///
/// Deliberately does NOT extend the session. `touch_session` does that as a
/// side effect, which is correct here - a person actively using the editor is
/// making these calls - but it means a browser tab left open on the editor
/// keeps the admin session alive. That is the same behaviour as leaving a tab
/// open on the admin itself, so it is at least not a surprise.
async fn verify(State(state): State<Arc<AppState>>, headers: HeaderMap) -> Response {
    let base = base_path(&headers);
    match touch_session(&state, &headers) {
        Some(_) => (StatusCode::OK, "ok").into_response(),
        None => {
            // NOT the original URI (Caddy sends it as X-Forwarded-Uri): the
            // tables editor is a single-page app whose deep links are not
            // meaningful to return to, and the admin root is one click from
            // everything.
            Redirect::to(&format!("{base}/")).into_response()
        }
    }
}

async fn healthz() -> &'static str {
    "ok"
}

fn render_login(base: &str, error: &str, code: StatusCode) -> Response {
    let html = LoginTemplate {
        base: base.to_string(),
        error: error.to_string(),
        year: common::current_year(),
    }
    .render()
    .unwrap_or_else(|_| "<h1>template error</h1>".into());
    (code, Html(html)).into_response()
}

async fn index(State(state): State<Arc<AppState>>, headers: HeaderMap) -> Response {
    let base = base_path(&headers);
    match touch_session(&state, &headers) {
        // 2026-11-28: the admin is People only now; the old dashboard and its tools are archived.
        Some(_) => Redirect::to(&format!("{base}/people")).into_response(),
        None => render_login(&base, "", StatusCode::OK),
    }
}

async fn login(
    State(state): State<Arc<AppState>>,
    headers: HeaderMap,
    body: String,
) -> Response {
    let base = base_path(&headers);
    // Check the gate BEFORE looking at the password. Verifying argon2 is
    // deliberately expensive; doing it while locked out would let someone
    // exhaust the CPU even though they can never succeed.
    {
        let mut gate = match state.gate.lock() {
            Ok(g) => g,
            Err(_) => return render_login(&base, "Internal error.", StatusCode::INTERNAL_SERVER_ERROR),
        };
        if let Some(until) = gate.locked_until {
            if Instant::now() < until {
                let secs = until.duration_since(Instant::now()).as_secs() + 1;
                return render_login(
                    &base,
                    &format!("Too many failed attempts. Try again in {secs} seconds."),
                    StatusCode::TOO_MANY_REQUESTS,
                );
            }
            gate.locked_until = None;
        }
    }

    let password = form_field(&body, "password").unwrap_or_default();
    if password.is_empty() {
        return render_login(&base, "Enter the password.", StatusCode::BAD_REQUEST);
    }

    let ok = verify_password(&state.password_hash, &password);

    let mut gate = match state.gate.lock() {
        Ok(g) => g,
        Err(_) => return render_login(&base, "Internal error.", StatusCode::INTERNAL_SERVER_ERROR),
    };

    if !ok {
        gate.fails += 1;
        if let Some(d) = Gate::lockout(gate.fails) {
            gate.locked_until = Some(Instant::now() + d);
        }
        tracing::warn!(fails = gate.fails, "admin: failed login");
        // Deliberately vague. "Wrong password" and "no such user" being
        // different messages is how someone learns which half they got right.
        return render_login(&base, "That did not work.", StatusCode::UNAUTHORIZED);
    }

    gate.fails = 0;
    gate.locked_until = None;
    drop(gate);

    let csrf = random_token();
    // The token is no longer random: it is a signed statement of when this
    // session began and what its CSRF value is. See "The signed session
    // cookie" above for why.
    let token = mint_token(&state, &csrf);
    let now = Instant::now();
    if let Ok(mut sessions) = state.sessions.lock() {
        sessions.insert(
            token.clone(),
            Session {
                csrf,
                created: now,
                last_seen: now,
            },
        );
    }
    tracing::info!("admin: signed in");

    let max_age = state.absolute_timeout.as_secs();
    let mut headers = HeaderMap::new();
    if let Ok(v) = session_cookie(&token, state.cookie_secure, max_age).parse() {
        headers.insert(header::SET_COOKIE, v);
    }
    // {base}/ and NOT "/". Caddy strips the prefix before this app sees the
    // request, so a bare "/" is the LANDING PAGE from the browser's point of
    // view -- signing in would bounce you out to the public site.
    (headers, Redirect::to(&format!("{base}/"))).into_response()
}

async fn logout(State(state): State<Arc<AppState>>, headers: HeaderMap) -> Response {
    let base = base_path(&headers);
    if let Some(token) = cookie_value(&headers) {
        if let Ok(mut sessions) = state.sessions.lock() {
            sessions.remove(&token);
        }
    }
    // FORGETTING IS NO LONGER ENOUGH. The cookie can rebuild its own session,
    // so dropping the map entry above would leave Sign out doing nothing at
    // all past the next request. This is the line that actually ends it.
    //
    // It ends EVERY admin session, not just this browser's. For a one-person
    // admin that is the behaviour you want from a button you press because
    // you are worried -- "sign out here" and "sign out everywhere" being
    // different buttons is a distinction worth having on a family site with
    // several people, and not on this one.
    revoke_all(&state);
    let mut out = HeaderMap::new();
    if let Ok(v) = clear_cookie(state.cookie_secure).parse() {
        out.insert(header::SET_COOKIE, v);
    }
    (out, Redirect::to(&format!("{base}/"))).into_response()
}

// -----------------------------------------------------------------------------
//  Slipstream: patching a list file instead of replacing it
//
//  THE ONE RULE THAT MAKES THIS SAFE TO USE CASUALLY: every entry has an id,
//  and sending the same id twice UPDATES that entry rather than adding a second
//  copy. Found a better phone number? Paste the whole entry again with the
//  number fixed. There is no "edit" mode to remember to use and no way to end
//  up with two Walnut Recreation Centers.
//
//  The id is written INTO the entry the first time it is stored, rather than
//  re-derived from the name on every read. That is what lets a name be changed
//  later without the entry being treated as a new one - which matters, because
//  the alternative silently turns "fix a typo in the name" into "add a
//  duplicate and orphan the original".
// -----------------------------------------------------------------------------

// -----------------------------------------------------------------------------
//  Who can sign in
// -----------------------------------------------------------------------------

fn read_people(state: &AppState) -> Vec<common::people::Person> {
    common::people::read(&state.people_file)
}

fn write_people(state: &AppState, list: &[common::people::Person]) -> std::io::Result<()> {
    common::people::write(&state.people_file, list)
}

/// Good enough to catch a typo, not a full RFC 5321 validator.
///
/// A wrong address here does not grant anyone access - it just means an account
/// nobody can use. So the cost of being slightly permissive is low, and the
/// cost of rejecting a legitimate odd address is a person who cannot sign in
/// and does not know why.
fn looks_like_email(e: &str) -> bool {
    let e = e.trim();
    match e.split_once('@') {
        Some((user, domain)) => {
            !user.is_empty()
                && domain.contains('.')
                && !domain.starts_with('.')
                && !domain.ends_with('.')
                && !e.contains(' ')
                && e.len() <= 254
        }
        None => false,
    }
}

async fn people_page(State(state): State<Arc<AppState>>, headers: HeaderMap) -> Response {
    let base = base_path(&headers);
    let Some((token, csrf)) = touch_session_full(&state, &headers) else {
        return render_login(&base, "Session expired. Sign in again.", StatusCode::UNAUTHORIZED);
    };
    let (flash, ok) = take_flash(&state, &token);
    render_people(&state, &base, &csrf, &flash, ok)
}

fn render_people(state: &AppState, base: &str, csrf: &str, flash: &str, ok: bool) -> Response {
    let trials = read_trials(state);
    let guests = guest_emails(&state.auth_passkeys_file);
    let pk_info = passkey_info_map(&state.auth_passkeys_file);
    let inv_info = invite_info_map(&state.guest_invites_file);
    let mut people: Vec<PersonView> = read_people(state)
        .iter()
        .map(|p| {
            let app_checks: Vec<AppCheck> = common::people::ALL_APPS
                .iter()
                .map(|&a| AppCheck {
                    name: a,
                    allowed: p.can_use(a),
                    level: p.level_for(a).unwrap_or("none").to_string(),
                })
                .collect();
            let apps_allowed = app_checks.iter().filter(|a| a.allowed).count();
            let is_guest = guests.contains(&p.email);
            let (passkeys, account_expires): (Vec<KeyView>, u64) = match pk_info.get(&p.email) {
                Some((ks, exp)) => (ks.clone(), *exp),
                None => (Vec::new(), 0),
            };
            // Display name: name field if set, else the email stem before '@',
            // so no raw email address ever appears on the row itself.
            let display_name = if !p.name.is_empty() {
                p.name.clone()
            } else {
                p.email.split('@').next().unwrap_or(&p.email).to_string()
            };
            let account_expires_label = if is_guest { unix_date(account_expires) } else { String::new() };
            let invited_label = if is_guest {
                inv_info.get(&p.email).cloned().unwrap_or_default()
            } else {
                String::new()
            };
            PersonView {
                email: p.email.clone(),
                has_password: p.has_password(),
                must_change: p.must_change,
                owner: is_owner(state, &p.email),
                app_checks,
                apps_allowed,
                theme: p.theme.clone(),
                name: p.name.clone(),
                signed_out: revoked_label(state, &p.email),
                trial: trial_label(&trials, &p.email),
                guest: is_guest,
                display_name,
                passkeys,
                account_expires_label,
                invited_label,
            }
        })
        .collect();
    people.sort_by(|a, b| a.email.cmp(&b.email));
    let fresh_app_checks: Vec<AppCheck> = common::people::ALL_APPS
        .iter()
        .map(|&a| AppCheck { name: a, allowed: false, level: "none".to_string() })
        .collect();
    let html = PeopleTemplate {
        base: base.to_string(),
        fresh_app_checks,
        themes: common::people::THEMES
            .iter()
            .map(|(key, _group, label, blurb)| ThemeChoice { key, label, blurb })
            .collect(),
        csrf: csrf.to_string(),
        flash: flash.to_string(),
        flash_ok: ok,
        people,
        min: common::people::MIN_PASSWORD,
        year: common::current_year(),
    }
    .render()
    .unwrap_or_else(|_| "<h1>template error</h1>".into());
    Html(html).into_response()
}

/// When this person was last signed out of everything.
fn revoked_label(state: &AppState, email: &str) -> String {
    let map: std::collections::HashMap<String, u64> = std::fs::read(&state.auth_revoked_file)
        .ok()
        .and_then(|b| serde_json::from_slice(&b).ok())
        .unwrap_or_default();
    match map.get(email) {
        Some(&t) if t > 0 => ago(t),
        _ => "never".into(),
    }
}

/// "3 of 8 used" when this person also holds a trial, empty otherwise.
fn trial_label(store: &common::trial::Store, email: &str) -> String {
    store
        .trials
        .iter()
        .find(|t| t.email == email)
        .map(|t| format!("{} of {} used", t.used, t.quota))
        .unwrap_or_default()
}

/// Sign one person out of everything: the website and both phone apps.
///
/// WRITES A TIMESTAMP, DOES NOT DELETE ANYTHING. The auth service records when
/// each cookie and each OIDC token was minted and refuses any that predates
/// this mark, so one number voids every credential the person holds without
/// this process needing to reach into the other one's memory. It also survives
/// a restart, which an in-memory revocation would not.
///
/// IT DOES NOT REMOVE THE ACCOUNT. They sign in again and carry on -- this is
/// the "their phone was stolen" button, not the "they no longer live here"
/// button, and the two should not be one control.
async fn people_signout(State(state): State<Arc<AppState>>, headers: HeaderMap, body: String) -> Response {
    let base = base_path(&headers);
    let Some((token, csrf)) = touch_session_full(&state, &headers) else {
        return render_login(&base, "Session expired. Sign in again.", StatusCode::UNAUTHORIZED);
    };
    if form_field(&body, "csrf").unwrap_or_default() != csrf {
        return flash_people(&state, &base, &token, "Bad form token. Reload and try again.", false);
    }

    let email = common::people::normalise(&form_field(&body, "email").unwrap_or_default());
    let people = read_people(&state);
    if common::people::find(&people, &email).is_none() {
        return flash_people(&state, &base, &token, "No such account.", false);
    }

    let mut map: std::collections::HashMap<String, u64> =
        std::fs::read(&state.auth_revoked_file)
            .ok()
            .and_then(|b| serde_json::from_slice(&b).ok())
            .unwrap_or_default();
    map.insert(email.clone(), common::people::now());

    if let Some(dir) = state.auth_revoked_file.parent() {
        std::fs::create_dir_all(dir).ok();
    }
    let written = serde_json::to_vec_pretty(&map).ok().and_then(|j| {
        // Written beside the target and renamed, so a crash mid-write cannot
        // leave a truncated revocation list -- which would fail OPEN.
        let tmp = state.auth_revoked_file.with_extension("tmp");
        std::fs::write(&tmp, j).ok()?;
        std::fs::rename(&tmp, &state.auth_revoked_file).ok()
    });

    match written {
        Some(_) => {
            tracing::info!(%email, "admin: signed out everywhere");
            flash_people(&state, &base, &token,
                &format!("{email} is signed out of the website and both apps. \
                          They can sign in again whenever they like."),
                true)
        }
        None => flash_people(&state, &base, &token, "Could not write the revocation list.", false),
    }
}

/// Remove one passkey from a person's entry in the auth service's passkeys.json.
/// The key is found by the short random `id` field (not the credential id),
/// same field shown in the revoke form. Safe to call for regular users and
/// guests alike -- it only removes a key, never the account.
async fn people_passkey_revoke(State(state): State<Arc<AppState>>, headers: HeaderMap, body: String) -> Response {
    let base = base_path(&headers);
    let Some((token, csrf)) = touch_session_full(&state, &headers) else {
        return render_login(&base, "Session expired. Sign in again.", StatusCode::UNAUTHORIZED);
    };
    if form_field(&body, "csrf").unwrap_or_default() != csrf {
        return flash_people(&state, &base, &token, "Bad form token. Reload and try again.", false);
    }

    let email = common::people::normalise(&form_field(&body, "email").unwrap_or_default());
    let key_id = form_field(&body, "key_id").unwrap_or_default();
    if email.is_empty() || key_id.is_empty() {
        return flash_people(&state, &base, &token, "Missing email or key id.", false);
    }

    let path = &state.auth_passkeys_file;
    let result: Result<(), String> = (|| {
        let text = std::fs::read_to_string(path)
            .map_err(|e| format!("Could not read passkeys.json: {e}"))?;
        let mut root: serde_json::Value = serde_json::from_str(&text)
            .map_err(|e| format!("passkeys.json does not parse: {e}"))?;
        let users = root["users"]
            .as_array_mut()
            .ok_or_else(|| "passkeys.json has no users array".to_string())?;
        let user = users
            .iter_mut()
            .find(|u| u["email"].as_str() == Some(&email))
            .ok_or_else(|| format!("No passkey entry for {email}"))?;
        let keys = user["keys"]
            .as_array_mut()
            .ok_or_else(|| "User has no keys array".to_string())?;
        let before = keys.len();
        keys.retain(|k| k["id"].as_str() != Some(&key_id));
        if keys.len() == before {
            return Err("Passkey not found (already removed?).".to_string());
        }
        let out = serde_json::to_vec_pretty(&root)
            .map_err(|e| format!("Could not serialise passkeys.json: {e}"))?;
        let tmp = path.with_extension("json.tmp");
        std::fs::write(&tmp, &out)
            .map_err(|e| format!("Could not write temp file: {e}"))?;
        std::fs::rename(&tmp, path)
            .map_err(|e| format!("Could not rename temp file: {e}"))
    })();

    match result {
        Ok(_) => {
            tracing::info!(%email, %key_id, "admin: passkey revoked");
            flash_people(&state, &base, &token, "Passkey revoked.", true)
        }
        Err(msg) => {
            tracing::warn!(%email, %key_id, error = %msg, "admin: passkey revoke failed");
            flash_people(&state, &base, &token, &msg, false)
        }
    }
}

// ===========================================================================
//  Trials -- invite codes, and who has redeemed one
// ===========================================================================

fn read_trials(state: &AppState) -> common::trial::Store {
    common::trial::read(&state.trials_file)
}

/// Unix seconds as something a person can read. Deliberately coarse: the exact
/// minute somebody redeemed a code is noise, and "3 days ago" is the question
/// actually being asked.
fn ago(then: u64) -> String {
    if then == 0 {
        return "never".into();
    }
    let secs = common::people::now().saturating_sub(then);
    match secs {
        0..=90 => "just now".into(),
        s if s < 3600 => format!("{} min ago", s / 60),
        s if s < 172_800 => format!("{} hr ago", s / 3600),
        s => format!("{} days ago", s / 86_400),
    }
}

/// Shared by "add somebody" and "set a new password", because the rules about
/// what makes an acceptable password must not be able to differ between the two
/// doors that set one.
fn check_password(pw: &str, again: &str) -> Result<String, String> {
    if pw.chars().count() < common::people::MIN_PASSWORD {
        return Err(format!(
            "Use at least {} characters.",
            common::people::MIN_PASSWORD
        ));
    }
    if pw != again {
        return Err("The two passwords don't match.".into());
    }
    common::people::hash_password(pw).map_err(|e| format!("Could not hash that: {e}"))
}

async fn people_add(State(state): State<Arc<AppState>>, headers: HeaderMap, body: String) -> Response {
    let base = base_path(&headers);
    let Some((token, csrf)) = touch_session_full(&state, &headers) else {
        return render_login(&base, "Session expired. Sign in again.", StatusCode::UNAUTHORIZED);
    };
    if form_field(&body, "csrf").unwrap_or_default() != csrf {
        return flash_people(&state, &base, &token, "Bad form token. Reload and try again.", false);
    }
    let email = common::people::normalise(&form_field(&body, "email").unwrap_or_default());
    if !looks_like_email(&email) {
        return flash_people(&state, &base, &token, "That does not look like an email address.", false);
    }
    let pw = form_field(&body, "password").unwrap_or_default();
    let again = form_field(&body, "confirm").unwrap_or_default();
    let hash = match check_password(&pw, &again) {
        Ok(h) => h,
        Err(e) => return flash_people(&state, &base, &token, &e, false),
    };

    let mut list = read_people(&state);
    if list.iter().any(|p| p.email == email) {
        return flash_people(&state, &base, &token,
            &format!("{email} already has an account. Use \"Set a new password\" instead."),
            false,
        );
    }
    let mut person = common::people::Person::new(&email);
    person.hash = hash;
    // OPT IN, and off by default. It used to be forced, which meant the
    // password you set stopped being the password the moment they first used
    // it - the opposite of "I set it and it stays set". Tick the box when you
    // want them to pick their own; leave it and yours is the password until
    // you change it here.
    //
    // Never for one of your own addresses: being made to choose a new password
    // for your own account, on a page you already signed in to, is nonsense.
    person.must_change = form_field(&body, "must_change").is_some() && !is_owner(&state, &email);
    let must_change_note = person.must_change;
    list.push(person);

    match write_people(&state, &list) {
        Ok(_) => {
            // The password is NEVER logged, here or anywhere. This line lands in
            // Loki and stays there.
            tracing::info!(email = %email, "admin: account created");
            flash_people(&state, &base, &token,
                &if must_change_note {
                    format!(
                        "{email} can sign in now. Give them that password - they will be \
                         asked to choose their own the first time they use it."
                    )
                } else {
                    format!(
                        "{email} can sign in now. That password stays theirs until you \
                         change it on this page."
                    )
                },
                true,
            )
        }
        Err(e) => flash_people(&state, &base, &token, &format!("Could not save: {e}"), false),
    }
}

/// Set a new password for somebody who already has an account.
///
/// This is the "they forgot it" path, and it is the ONLY one - there is no
/// reset email, because there is no mail service. That is a deliberate trade:
/// the thing that resets a password is you, in person or on the phone, which is
/// a stronger check than an inbox anyway.
async fn people_password(State(state): State<Arc<AppState>>, headers: HeaderMap, body: String) -> Response {
    let base = base_path(&headers);
    let Some((token, csrf)) = touch_session_full(&state, &headers) else {
        return render_login(&base, "Session expired. Sign in again.", StatusCode::UNAUTHORIZED);
    };
    if form_field(&body, "csrf").unwrap_or_default() != csrf {
        return flash_people(&state, &base, &token, "Bad form token. Reload and try again.", false);
    }
    let email = common::people::normalise(&form_field(&body, "email").unwrap_or_default());
    let pw = form_field(&body, "password").unwrap_or_default();
    let again = form_field(&body, "confirm").unwrap_or_default();
    let hash = match check_password(&pw, &again) {
        Ok(h) => h,
        Err(e) => return flash_people(&state, &base, &token, &e, false),
    };

    let mut list = read_people(&state);
    let Some(i) = list.iter().position(|p| p.email == email) else {
        return flash_people(&state, &base, &token, "Nobody here has that address.", false);
    };
    list[i].hash = hash;
    list[i].must_change = form_field(&body, "must_change").is_some() && !is_owner(&state, &email);
    let must_change_note = list[i].must_change;

    match write_people(&state, &list) {
        Ok(_) => {
            tracing::info!(email = %email, "admin: password reset");
            flash_people(&state, &base, &token,
                &if must_change_note {
                    format!(
                        "New password set for {email}. The old one no longer works, and \
                         they will be asked to choose their own."
                    )
                } else {
                    format!(
                        "New password set for {email}. The old one no longer works, and \
                         any session it created is dead on their next click."
                    )
                },
                true,
            )
        }
        Err(e) => flash_people(&state, &base, &token, &format!("Could not save: {e}"), false),
    }
}

/// The submitted checkbox names -> the ALL_APPS-ordered, de-duped,
/// bogus-value-dropped list to store in Person::apps. Saving through this
/// form is always what flips Person::apps_unrestricted to false -- ticking
/// every box here is a DIFFERENT, later, narrower thing than an account that
/// was simply never touched, even though the visible checkboxes look
/// identical either way. See Person::apps_unrestricted's own doc comment.
/// The dropdowns come back as lvl_<app>=none|view|full. Anything unknown --
/// an app not shipped, a level not offered -- is dropped, same posture as
/// the old checkbox parser: the form is input, ALL_APPS and LEVELS are truth.
/// "full" stores the bare name, so files written today read identically to
/// files written before levels existed.
// -----------------------------------------------------------------------------
//  Guest invites: pre-build an account (label, which pages, how long) and
//  hand out a short link instead of an email address and a typed password.
//  See common::guest_invite for the code storage this writes, and
//  auth's passkeys.rs "Guest invites" section for how the link is redeemed.
// -----------------------------------------------------------------------------

/// Makes "Brandon" into "Brandon", a second "Brandon" into "Brandon-2", and so
/// on -- so Jason never has to think about it when he reuses a label (six
/// throwaway test accounts can all just be called "Test"). Checked against
/// every existing Person's name AND every invite already minted (redeemed or
/// not), so two invites sent the same afternoon do not collide either.
fn disambiguate_label(state: &AppState, wanted: &str) -> String {
    let wanted = wanted.trim();
    let people = read_people(state);
    let invites = common::guest_invite::read(&state.guest_invites_file);
    let taken = |candidate: &str| {
        people.iter().any(|p| p.name.eq_ignore_ascii_case(candidate))
            || invites.invites.iter().any(|i| i.label.eq_ignore_ascii_case(candidate))
    };
    if !taken(wanted) {
        return wanted.to_string();
    }
    let mut n = 2u32;
    loop {
        let candidate = format!("{wanted}-{n}");
        if !taken(&candidate) {
            return candidate;
        }
        n += 1;
    }
}

/// A 256-character random password, hashed and stored exactly like any other
/// account's -- see Person::hash -- but never shown to Jason or the guest.
/// Its only job is satisfying issue_session's existing requirement that a
/// person have SOME password on file for a passkey sign-in to validate (see
/// the big comment at the top of auth's passkeys.rs); the guest only ever
/// authenticates with their passkey. 256 characters, not 256 bits, is Jason's
/// own explicit choice -- far beyond anything brute-forceable either way, but
/// this is the length he asked for.
fn random_guest_password() -> String {
    use rand::Rng as _;
    const ALPHABET: &[u8] = b"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789";
    let mut bytes = [0u8; 256];
    rand::rand_core::UnwrapErr(rand::rngs::SysRng).fill_bytes(&mut bytes);
    bytes.iter().map(|b| ALPHABET[*b as usize % ALPHABET.len()] as char).collect()
}

/// A placeholder "email" for a guest who was never asked for one.
/// people.json is keyed by email everywhere (see common::people::find) --
/// this exists purely to satisfy that, is never shown to the guest or typed
/// by anyone, and is built from the label plus random characters so two
/// invites with the same label never collide even before disambiguation is
/// considered (disambiguate_label handles the HUMAN-visible collision; this
/// handles the MACHINE key, independently, belt and suspenders).
fn synthetic_guest_email(label: &str) -> String {
    use rand::Rng as _;
    let slug: String = label
        .to_ascii_lowercase()
        .chars()
        .map(|c| if c.is_ascii_alphanumeric() { c } else { '-' })
        .collect();
    let slug: String = slug.chars().take(24).collect();
    let mut suffix = [0u8; 4];
    rand::rand_core::UnwrapErr(rand::rngs::SysRng).fill_bytes(&mut suffix);
    let suffix: String = suffix.iter().map(|b| format!("{b:02x}")).collect();
    format!("guest-{slug}-{suffix}@invite.local")
}

/// Sets `guest`, `account_expires` and an empty `keys` list on a brand-new
/// entry in the auth service's passkeys.json, WITHOUT the strongly-typed
/// UserKeys/PasskeyFile structs those live as in auth/src/passkeys.rs.
///
/// WHY RAW JSON, NOT THE REAL TYPE. This binary and the auth binary are
/// separate crates with no shared library between them beyond `common` (see
/// rust/Cargo.toml's workspace members) -- importing auth's PasskeyFile here
/// would mean depending on the `auth` binary crate as a library AND pulling
/// in webauthn-rs (which stores a real Passkey object inside every existing
/// key), purely to write four fields on a user who starts with zero keys.
/// The alternative this function takes -- read the file as a generic
/// serde_json::Value, touch only the fields a brand-new guest entry needs,
/// leave every existing user's `keys` array completely untouched because it
/// is never parsed, just carried through -- changes nothing about the
/// file's real shape or any OTHER account in it, and does not require this
/// crate to understand what a Passkey object looks like at all.
///
/// Only ever called for a BRAND NEW account this same request just created
/// in people.json, so there is never an existing entry to merge against;
/// this always inserts fresh.
fn patch_new_guest_entry(
    path: &std::path::Path,
    email: &str,
    label: &str,
    account_expires: u64,
) -> std::io::Result<()> {
    let text = std::fs::read_to_string(path).unwrap_or_default();
    let mut root: serde_json::Value = if text.trim().is_empty() {
        serde_json::json!({ "users": [] })
    } else {
        serde_json::from_str(&text).map_err(|e| {
            std::io::Error::new(std::io::ErrorKind::InvalidData, format!("passkeys.json does not parse: {e}"))
        })?
    };
    let users = root
        .get_mut("users")
        .and_then(|u| u.as_array_mut())
        .ok_or_else(|| std::io::Error::new(std::io::ErrorKind::InvalidData, "passkeys.json has no \"users\" array"))?;
    users.push(serde_json::json!({
        "email": email,
        "user_id": "",
        "label": label,
        "keys": [],
        "passkey_only": false,
        "offer_snooze_until": 0,
        "offer_never": false,
        "cap": 0,
        "guest": true,
        "account_expires": account_expires
    }));
    if let Some(dir) = path.parent() {
        std::fs::create_dir_all(dir)?;
    }
    let out = serde_json::to_vec_pretty(&root)
        .map_err(|e| std::io::Error::new(std::io::ErrorKind::InvalidData, e))?;
    let tmp = path.with_extension("json.tmp");
    std::fs::write(&tmp, out)?;
    std::fs::rename(&tmp, path)
}

/// Any whole number of days from 1 to 365 -- free text, Jason's own request,
/// rather than the fixed 1/7/30 picker. The underlying guest-account system
/// (see auth's exec_guest/enrol_allowed) still always requires SOME end
/// date -- a guest account never has true no-expiration -- so this validates
/// a count, not a date, same "must be a real positive number, with a sane
/// ceiling so a typo cannot create an effectively-permanent account" spirit
/// as exec_guest's own parse_end_of_day check, just for a day COUNT instead
/// of a calendar date.
///
/// 365 is the ceiling, not a magic number: the one passkey a guest account
/// may hold is capped at a 30-day loaner internally (see auth's
/// enrol_allowed/fit_loaner_days) regardless of how long the ACCOUNT itself
/// lasts, so a very long custom expiry (anything over 30 days) means the
/// guest's one passkey will need remaking once it hits that 30-day loaner
/// ceiling even though the account stays valid -- worth knowing, not a bug.
fn guest_expiry(days: u64, now: u64) -> Result<u64, &'static str> {
    match days {
        1..=365 => Ok(now + days * 86400),
        0 => Err("Pick at least 1 day."),
        _ => Err("365 days is the most an invite can run for."),
    }
}

async fn people_invite_add(State(state): State<Arc<AppState>>, headers: HeaderMap, body: String) -> Response {
    let base = base_path(&headers);
    let Some((token, csrf)) = touch_session_full(&state, &headers) else {
        return render_login(&base, "Session expired. Sign in again.", StatusCode::UNAUTHORIZED);
    };
    if form_field(&body, "csrf").unwrap_or_default() != csrf {
        return flash_people(&state, &base, &token, "Bad form token. Reload and try again.", false);
    }
    let raw_label = form_field(&body, "label").unwrap_or_default();
    let raw_label = raw_label.trim();
    if raw_label.is_empty() {
        return flash_people(&state, &base, &token, "Give the invite a label -- a name for your own reference.", false);
    }
    if raw_label.chars().count() > 40 {
        return flash_people(&state, &base, &token, "Keep the label to 40 characters or fewer.", false);
    }
    let days: u64 = form_field(&body, "days").unwrap_or_default().parse().unwrap_or(0);
    let now = common::people::now();
    let expires = match guest_expiry(days, now) {
        Ok(e) => e,
        Err(m) => return flash_people(&state, &base, &token, m, false),
    };

    let label = disambiguate_label(&state, raw_label);
    let email = synthetic_guest_email(&label);
    let apps = apps_from_levels(|k| form_field(&body, k));
    if apps.is_empty() {
        return flash_people(&state, &base, &token,
            "Pick at least one page for this guest -- an invite with no pages would sign them in to nothing.", false);
    }

    let hash = match common::people::hash_password(&random_guest_password()) {
        Ok(h) => h,
        Err(e) => return flash_people(&state, &base, &token, &format!("Could not set that up: {e}"), false),
    };
    let mut person = common::people::Person::new(&email);
    person.hash = hash;
    person.must_change = false;
    person.apps_unrestricted = false;
    person.apps = apps;
    person.name = label.clone();

    let mut people = read_people(&state);
    people.push(person);
    if let Err(e) = write_people(&state, &people) {
        return flash_people(&state, &base, &token, &format!("Could not save the account: {e}"), false);
    }

    if let Err(e) = patch_new_guest_entry(&state.auth_passkeys_file, &email, &label, expires) {
        tracing::error!(email = %email, "could not set up the guest passkey entry: {e}");
        return flash_people(&state, &base, &token,
            &format!("The account was created but the guest/passkey settings could not be saved: {e}. \
                      Remove {email} on this page before trying again."),
            false);
    }

    let code = common::guest_invite::new_code();
    let mut store = common::guest_invite::read(&state.guest_invites_file);
    store.invites.push(common::guest_invite::Invite {
        code_hash: common::guest_invite::code_hash(&code),
        target_email: email.clone(),
        label: label.clone(),
        days,
        created: now,
        redeemed: false,
        redeemed_at: 0,
    });
    if let Err(e) = common::guest_invite::write(&state.guest_invites_file, &store) {
        tracing::error!(email = %email, "could not save the invite code: {e}");
        return flash_people(&state, &base, &token,
            &format!("The account was created but the invite link could not be saved: {e}. \
                      Remove {email} on this page before trying again."),
            false);
    }

    tracing::info!(label = %label, days, "admin: guest invite minted");
    let link = format!("{}/invite?c={}", state.invite_link_base.trim_end_matches('/'), code);
    flash_people(&state, &base, &token,
        &format!(
            "Invite ready for \"{label}\" (expires in {days} day{}). Send this link -- it works once: {link}",
            if days == 1 { "" } else { "s" }
        ),
        true)
}

fn apps_from_levels(get: impl Fn(&str) -> Option<String>) -> Vec<String> {
    let mut out = Vec::new();
    for &a in common::people::ALL_APPS {
        match get(&format!("lvl_{a}")).as_deref() {
            Some("full") => out.push(a.to_string()),
            Some(l) if common::people::LEVELS.iter().any(|(k, _)| *k == l) => {
                out.push(format!("{a}:{l}"))
            }
            _ => {}
        }
    }
    out
}

/// The form's apps plus any old grant whose name is not in ALL_APPS (the form
/// has no control for those, so it cannot have meant to remove them).
fn keep_unlisted(old: &[String], mut from_form: Vec<String>) -> Vec<String> {
    for g in old {
        let name = g.split(':').next().unwrap_or(g);
        if !common::people::ALL_APPS.contains(&name) && !from_form.contains(g) {
            from_form.push(g.clone());
        }
    }
    from_form
}

/// Which pages a person may reach through the shared sign-in -- see
/// common::people::Person::apps and app_for_uri() in the auth service.
async fn people_apps(State(state): State<Arc<AppState>>, headers: HeaderMap, body: String) -> Response {
    let base = base_path(&headers);
    let Some((token, csrf)) = touch_session_full(&state, &headers) else {
        return render_login(&base, "Session expired. Sign in again.", StatusCode::UNAUTHORIZED);
    };
    if form_field(&body, "csrf").unwrap_or_default() != csrf {
        return flash_people(&state, &base, &token, "Bad form token. Reload and try again.", false);
    }
    let email = common::people::normalise(&form_field(&body, "email").unwrap_or_default());

    // An owner reaches everything regardless of this list -- is_owner() is
    // checked ahead of it everywhere that matters -- so narrowing it here
    // would look like it does something it does not.
    if is_owner(&state, &email) {
        return flash_people(&state, &base, &token,
            &format!("{email} is your own account, so access here is not narrowed by this."), false);
    }

    let apps = apps_from_levels(|k| form_field(&body, k));

    let mut list = read_people(&state);
    let Some(i) = list.iter().position(|p| p.email == email) else {
        return flash_people(&state, &base, &token, "Nobody here has that address.", false);
    };
    // Touching Save is the explicit narrowing action -- see
    // apps_unrestricted's own doc comment for why this can never again be
    // inferred from apps being empty.
    list[i].apps_unrestricted = false;
    // Grants this form cannot show (not in ALL_APPS, e.g. "garden", which
    // can_use reads directly) are kept as they were. Before 2026-12-17 a Save
    // silently dropped them: Robin Lee would have lost his Garden Library.
    let apps = keep_unlisted(&list[i].apps, apps);
    list[i].apps = apps.clone();

    // The start-page look, from the same form and the same Save button.
    //
    // VALIDATED AGAINST THE SHIPPED LIST, not trusted. This arrives as a form
    // field and a form field is whatever the sender typed; an unknown value
    // falls back to plain rather than being stored, so a renamed or removed
    // theme leaves somebody with a boring page instead of a broken one.
    //
    // It grants nothing -- see Person::theme. Appearance and access are
    // separate decisions that happen to share a button.
    // Their name, from the same form. Trimmed and length-capped: this is
    // rendered on their page, and an unbounded form field is not something to
    // paste into HTML on trust. Askama escapes it on the way out as well.
    let name = form_field(&body, "name").unwrap_or_default();
    let name = name.trim();
    list[i].name = name.chars().take(40).collect();

    let theme = form_field(&body, "theme").unwrap_or_default();
    list[i].theme = if common::people::theme_exists(&theme) {
        theme
    } else {
        String::new()
    };
    let theme_label = common::people::THEMES
        .iter()
        .find(|(k, _, _, _)| *k == list[i].theme)
        .map(|(_, _, label, _)| *label)
        .unwrap_or("Plain");

    match write_people(&state, &list) {
        Ok(_) => {
            tracing::info!(email = %email, apps = ?apps, "admin: access changed");
            let msg = if apps.is_empty() {
                format!("{email} can no longer reach anything on the list. \
                        Tick at least one page, or Remove them if that is what you meant.")
            } else if apps.len() == common::people::ALL_APPS.len() {
                format!("{email} can reach everything -- ticking every box here is still \
                        narrower than never touching this at all, so a page added later \
                        will need its own box ticked for them.")
            } else {
                format!("{email} can now reach: {}. Start page: {}.", apps.join(", "), theme_label)
            };
            flash_people(&state, &base, &token, &msg, true)
        }
        Err(e) => flash_people(&state, &base, &token, &format!("Could not save: {e}"), false),
    }
}

async fn people_remove(State(state): State<Arc<AppState>>, headers: HeaderMap, body: String) -> Response {
    let base = base_path(&headers);
    let Some((token, csrf)) = touch_session_full(&state, &headers) else {
        return render_login(&base, "Session expired. Sign in again.", StatusCode::UNAUTHORIZED);
    };
    if form_field(&body, "csrf").unwrap_or_default() != csrf {
        return flash_people(&state, &base, &token, "Bad form token. Reload and try again.", false);
    }
    let email = common::people::normalise(&form_field(&body, "email").unwrap_or_default());
    // AN OWNER CANNOT BE REMOVED. This page is a column of Remove buttons and
    // the one next to your own address does nothing you would ever want. There
    // is no confirmation dialog here and there should not be one - a refusal
    // that cannot be clicked through is better than a question that can.
    if is_owner(&state, &email) {
        return flash_people(&state, &base, &token,
            &format!("{email} is your own account, so it cannot be removed here. \
                      Edit ADMIN_OWNERS in .env if that is really what you want."), false);
    }

    let mut list = read_people(&state);
    let before = list.len();
    list.retain(|p| p.email != email);
    if list.len() == before {
        return flash_people(&state, &base, &token, "That address was not on the list.", false);
    }
    // REFUSE TO EMPTY THE LIST. An empty allowlist means nobody can sign in to
    // anything, including you - and the only way back is editing a file on the
    // PC. Easy to do by accident when tidying up; impossible to undo remotely.
    if list.is_empty() {
        return flash_people(&state, &base, &token,
            "That is the last person on the list. Removing them would lock everyone \
             out, including you, so it was not saved. Add someone else first.", false);
    }
    match write_people(&state, &list) {
        Ok(_) => {
            tracing::info!(email = %email, "admin: removed from the sign-in list");
            flash_people(&state, &base, &token,
                &format!("{email} removed. Any session they had is dead on their next click."), true)
        }
        Err(e) => flash_people(&state, &base, &token, &format!("Could not save: {e}"), false),
    }
}

// -----------------------------------------------------------------------------
//  The picture backlog
//
//  WHAT THIS IS FOR. Kitchen and kb each already have a real way to find or
//  draw a picture for something missing one -- Kitchen's guide page has a
//  "Draw pictures" button, kb's article page has "Find a photo" / upload /
//  generate, all per-item. What neither has is a single place that says
//  "here is everything, across both, still waiting on one" -- so this page
//  is deliberately just an AGGREGATE, a LINK, and an APPROVE button. It does
//  not draw or fetch a single picture itself; that stays where it already
//  works, one click away.
//
//  THE GPU CONTROL exists because of one thing caught live while building
//  this: on a 12GB card, Ollama routinely leaves 9+ GB pinned to whatever
//  chat model was last asked something (expires_at years in the future, not
//  Ollama's own 10-minute default -- something keeps re-triggering it before
//  it lapses), which leaves imagine (the actual picture-drawing service, 8.2GB
//  needed) with no room. "Free the GPU" unloads whatever Ollama currently
//  has loaded via its own HTTP API (POST /api/generate with keep_alive: 0,
//  Ollama's documented immediate-unload call) so a click-through to draw a
//  picture actually has somewhere to run. Nothing here changes
//  OLLAMA_KEEP_ALIVE or any other config -- it is a live, on-demand action,
//  and whatever was unloaded reloads itself the next time anything asks it a
//  question, so there is no separate "turn back on" step.
// -----------------------------------------------------------------------------

// -----------------------------------------------------------------------------
//  Small helpers
// -----------------------------------------------------------------------------

/// Pull one field out of an application/x-www-form-urlencoded body.
///
/// Hand-rolled rather than pulling in a form-parsing crate: this reads exactly
/// one field from one form, and the decoding rules are small enough to see.
fn form_field(body: &str, name: &str) -> Option<String> {
    for pair in body.split('&') {
        let mut it = pair.splitn(2, '=');
        let k = it.next()?;
        if k != name {
            continue;
        }
        let v = it.next().unwrap_or("");
        return Some(url_decode(v));
    }
    None
}

fn url_decode(s: &str) -> String {
    let bytes = s.as_bytes();
    let mut out: Vec<u8> = Vec::with_capacity(bytes.len());
    let mut i = 0;
    while i < bytes.len() {
        match bytes[i] {
            b'+' => {
                out.push(b' ');
                i += 1;
            }
            b'%' if i + 2 < bytes.len() => {
                let hi = (bytes[i + 1] as char).to_digit(16);
                let lo = (bytes[i + 2] as char).to_digit(16);
                match (hi, lo) {
                    (Some(h), Some(l)) => {
                        out.push((h * 16 + l) as u8);
                        i += 3;
                    }
                    _ => {
                        out.push(bytes[i]);
                        i += 1;
                    }
                }
            }
            b => {
                out.push(b);
                i += 1;
            }
        }
    }
    String::from_utf8_lossy(&out).into_owned()
}

fn verify_password(hash: &str, password: &str) -> bool {
    match PasswordHash::new(hash) {
        Ok(parsed) => Argon2::default()
            .verify_password(password.as_bytes(), &parsed)
            .is_ok(),
        Err(e) => {
            tracing::error!("ADMIN_PASSWORD_HASH is not a valid argon2 hash: {e}");
            false
        }
    }
}

fn hash_password(password: &str) -> anyhow::Result<String> {
    Argon2::default()
    .hash_password(password.as_bytes())
        .map(|h| h.to_string())
        .map_err(|e| anyhow::anyhow!("could not hash: {e}"))
}

// -----------------------------------------------------------------------------

fn main() -> anyhow::Result<()> {
    // `admin hash "some password"` prints a hash and exits.
    //
    // This lives in the same binary so there is nothing extra to install and no
    // website that wants your password in a text box. Run it through Docker:
    //   docker compose -f docker-compose.web.yml run --rm admin hash "your password"
    let args: Vec<String> = std::env::args().collect();
    if args.len() >= 2 && args[1] == "hash" {
        // TWO WAYS IN, and the quiet one is the better one.
        //
        //   admin hash "the password"   <- convenient, but the password is
        //                                  now in the process list, in shell
        //                                  history, and in `docker ps` output
        //                                  for as long as it runs.
        //   echo "the password" | admin hash   <- nothing to read anywhere.
        //
        // admin-password.ps1 uses the second form, which is why it can prompt
        // for a password without ever putting it on a command line.
        let pw = match args.get(2) {
            Some(p) if !p.is_empty() => p.clone(),
            _ => {
                let mut line = String::new();
                if std::io::stdin().read_line(&mut line).is_err() {
                    eprintln!("usage: admin hash \"your password\"");
                    eprintln!("   or: echo \"your password\" | admin hash");
                    std::process::exit(2);
                }
                line.trim_end_matches(['\r', '\n']).to_string()
            }
        };
        if pw.is_empty() {
            eprintln!("No password given. Nothing to hash.");
            std::process::exit(2);
        }
        println!("{}", hash_password(&pw)?);
        eprintln!();
        eprintln!("Put that whole line in ai-stack\\.env as:");
        eprintln!("  ADMIN_PASSWORD_HASH=<the line above>");
        eprintln!();
        eprintln!("It contains $ characters. In docker-compose they must be");
        eprintln!("doubled ($$) OR the value must be single-quoted in .env.");
        return Ok(());
    }

    common::init_local_offset();
    common::init_tracing("admin");
    common::runtime()?.block_on(run())
}

async fn run() -> anyhow::Result<()> {
    // A MISCONFIGURATION IS NOT A CRASH, so it does not get a crash's output.
    //
    // Returning these as anyhow errors printed a stack backtrace above the
    // message, which makes "you forgot to set a password" look like a panic and
    // buries the one line that tells you what to do. Print and exit instead.
    let password_hash = match common::env_required("ADMIN_PASSWORD_HASH") {
        Ok(h) if !h.trim().is_empty() => h,
        _ => {
            eprintln!("ADMIN_PASSWORD_HASH is not set, so there would be no password at all.");
            eprintln!("Refusing to start rather than serving an unprotected admin.");
            eprintln!();
            eprintln!("Generate one with:");
            eprintln!("  docker compose -f docker-compose.web.yml run --rm admin hash \"your password\"");
            eprintln!();
            eprintln!("Then put it in .env, SINGLE-QUOTED:");
            eprintln!("  ADMIN_PASSWORD_HASH='$argon2id$v=19$...'");
            std::process::exit(1);
        }
    };

    // Check the hash parses at STARTUP, not at the first login attempt. A hash
    // that does not parse means nobody can ever sign in, and discovering that
    // from a phone at 11pm is worse than discovering it here.
    if PasswordHash::new(&password_hash).is_err() {
        eprintln!("ADMIN_PASSWORD_HASH is set but is not a valid argon2 hash.");
        eprintln!();
        eprintln!("It should start with $argon2id$ and end with a long base64 blob.");
        eprintln!("The usual cause: it was put in .env unquoted, so docker compose");
        eprintln!("expanded the $ sections away as if they were variables.");
        eprintln!("Fix by single-quoting the whole value in .env.");
        eprintln!();
        eprintln!("What this process actually received:");
        // Show ONLY the shape, never the value - this lands in logs.
        eprintln!("  {} characters, starts with {:?}",
            password_hash.len(),
            password_hash.chars().take(9).collect::<String>());
        std::process::exit(1);
    }

    // Cloned BEFORE the move into the struct. Reading it back out of `state`
    // would work too, but this keeps the signing key's provenance on one line.
    let password_hash_for_secret = password_hash.clone();

    let state = Arc::new(AppState {
        password_hash,
        data_dir: PathBuf::from(common::env_or("ADMIN_DATA_DIR", "/data/site")),
        people_file: PathBuf::from(common::env_or("ADMIN_PEOPLE_FILE", "/data/auth/people.json")),
        trials_file: PathBuf::from(common::env_or("ADMIN_TRIALS_FILE", "/data/auth/trials.json")),
        guest_invites_file: PathBuf::from(
            common::env_or("ADMIN_GUEST_INVITES_FILE", "/data/auth/guest-invites.json")),
        auth_passkeys_file: PathBuf::from(
            common::env_or("ADMIN_AUTH_PASSKEYS_FILE", "/data/auth/passkeys.json")),
        invite_link_base: common::env_or(
            "ADMIN_INVITE_LINK_BASE", "https://example.org/auth"),
        auth_revoked_file: PathBuf::from(
            common::env_or("ADMIN_AUTH_REVOKED_FILE", "/data/auth/revoked.json")),
        backup_dir: PathBuf::from(common::env_or("ADMIN_BACKUP_DIR", "/data/backups")),
        cookie_secure: common::env_bool("ADMIN_COOKIE_SECURE", true),
        idle_timeout: Duration::from_secs(
            common::env_or("ADMIN_IDLE_MINUTES", "20").parse::<u64>().unwrap_or(20) * 60,
        ),
        absolute_timeout: Duration::from_secs(
            common::env_or("ADMIN_SESSION_HOURS", "8").parse::<u64>().unwrap_or(8) * 3600,
        ),
        max_upload: common::env_or("ADMIN_MAX_UPLOAD_MB", "8")
            .parse::<usize>()
            .unwrap_or(8)
            * 1024
            * 1024,
        sessions: Mutex::new(HashMap::new()),
        flash: Mutex::new(HashMap::new()),
        secret: password_hash_for_secret.into_bytes(),
        // Lives beside people.json, on the Windows folder that is already
        // bind-mounted and already backed up -- not in a Docker volume, for
        // the same reason people.json is not.
        revoke_file: PathBuf::from(common::env_or("ADMIN_PEOPLE_FILE", "/data/auth/people.json"))
            .parent()
            .unwrap_or(Path::new("/data/auth"))
            .join("admin-revoked"),
        // YOUR addresses. Comma separated in .env if they ever change.
        owners: common::env_or("ADMIN_OWNERS", "user1@example.com")
            .split(',')
            .map(common::people::normalise)
            .filter(|e| !e.is_empty())
            .collect(),
        gate: Mutex::new(Gate {
            fails: 0,
            locked_until: None,
        }),
        http: reqwest::Client::builder()
            .timeout(Duration::from_secs(15))
            .build()
            .expect("reqwest client with a fixed timeout always builds"),
        kitchen_url: common::env_or("PICTURES_KITCHEN_URL", "http://kitchen:8003"),
        kitchen_secret: common::env_or("KITCHEN_INTERNAL_SECRET", ""),
        kb_url: common::env_or("PICTURES_KB_URL", "http://kb:8014"),
        kb_secret: common::env_or("KB_TICKET_SECRET", ""),
        ollama_url: common::env_or("PICTURES_OLLAMA_URL", "http://ollama:11434"),
        imagine_url: common::env_or("PICTURES_IMAGINE_URL", "http://imagine:8020"),
        approved_file: PathBuf::from(common::env_or("ADMIN_DATA_DIR", "/data/site"))
            .join("approved-pictures.json"),
    });

    std::fs::create_dir_all(&state.data_dir).ok();
    std::fs::create_dir_all(&state.backup_dir).ok();

    tracing::info!(
        data_dir = %state.data_dir.display(),
        idle_min = state.idle_timeout.as_secs() / 60,
        session_h = state.absolute_timeout.as_secs() / 3600,
        secure_cookie = state.cookie_secure,
        "admin ready"
    );

    let app = Router::new()
        .route("/", get(index))
        .route("/people", get(people_page))
        .route("/people/add", post(people_add))
        .route("/people/password", post(people_password))
        .route("/people/apps", post(people_apps))
        .route("/people/invite", post(people_invite_add))
        .route("/people/remove", post(people_remove))
        .route("/people/signout", post(people_signout))
        .route("/people/passkey-revoke", post(people_passkey_revoke))
        .route("/login", post(login))
        .route("/logout", post(logout))
        .route("/verify", get(verify))
        .route("/healthz", get(healthz))
        .with_state(state);

    common::serve(app, common::env_u16("APP_PORT", 8011)).await
}

// -----------------------------------------------------------------------------
//  Tests for the patch logic
//
//  These cover the ways a patch can quietly do the WRONG thing rather than fail
//  - duplicating instead of updating, removing the wrong row, dropping a key
//  somebody hand-wrote. A patch that errors is visible on screen; a patch that
//  succeeds and loses an entry is not, and that is the whole reason this file
//  is patched rather than replaced.
// -----------------------------------------------------------------------------
#[cfg(test)]
mod tests {
    use super::*;
    use serde_json::json;

    #[test]
    fn guest_emails_finds_only_guest_rows() {
        let dir = std::env::temp_dir().join("admin-guest-emails-test");
        std::fs::create_dir_all(&dir).unwrap();
        let p = dir.join("passkeys.json");
        std::fs::write(
            &p,
            br#"{"users":[
                {"email":"jason@example.com","guest":false},
                {"email":"guest-test-ab12@invite.local","guest":true},
                {"email":"guest-brandon-9f01@invite.local","guest":true}
            ]}"#,
        )
        .unwrap();

        let set = guest_emails(&p);
        assert_eq!(set.len(), 2);
        assert!(set.contains("guest-test-ab12@invite.local"));
        assert!(set.contains("guest-brandon-9f01@invite.local"));
        assert!(!set.contains("jason@example.com"));
        std::fs::remove_file(&p).ok();
    }

    #[test]
    fn guest_emails_fails_safe_to_empty_on_a_missing_or_bad_file() {
        let missing = std::env::temp_dir().join("admin-guest-emails-does-not-exist.json");
        assert!(guest_emails(&missing).is_empty());

        let dir = std::env::temp_dir().join("admin-guest-emails-bad-test");
        std::fs::create_dir_all(&dir).unwrap();
        let p = dir.join("passkeys.json");
        std::fs::write(&p, b"not valid json at all").unwrap();
        assert!(guest_emails(&p).is_empty());
        std::fs::remove_file(&p).ok();
    }


    #[test]
    fn guest_expiry_accepts_any_day_count_from_1_to_365() {
        let now = 1_000_000u64;
        assert_eq!(guest_expiry(1, now), Ok(now + 86400));
        assert_eq!(guest_expiry(2, now), Ok(now + 2 * 86400));
        assert_eq!(guest_expiry(7, now), Ok(now + 7 * 86400));
        assert_eq!(guest_expiry(30, now), Ok(now + 30 * 86400));
        assert_eq!(guest_expiry(365, now), Ok(now + 365 * 86400));
        assert!(guest_expiry(0, now).is_err(), "zero days must still be refused");
        assert!(guest_expiry(366, now).is_err(), "the 365-day ceiling must still be enforced");
        assert!(guest_expiry(10_000, now).is_err(), "a wildly large typo must still be refused");
    }

    #[test]
    fn random_guest_password_is_256_characters_and_differs_each_time() {
        let a = random_guest_password();
        let b = random_guest_password();
        assert_eq!(a.chars().count(), 256);
        assert!(a.chars().all(|c| c.is_ascii_alphanumeric()));
        assert_ne!(a, b, "two calls must not produce the same password");
    }

    #[test]
    fn synthetic_guest_email_looks_like_an_email_and_never_collides() {
        let a = synthetic_guest_email("Brandon");
        let b = synthetic_guest_email("Brandon");
        assert!(a.contains('@'), "must satisfy looks_like_email's basic shape");
        assert!(a.starts_with("guest-brandon-"));
        assert_ne!(a, b, "same label, two invites: must not produce the same placeholder email");
    }

    #[test]
    fn synthetic_guest_email_strips_characters_that_are_not_alphanumeric() {
        let e = synthetic_guest_email("Robin's Garden!!");
        assert!(!e.contains('\''));
        assert!(!e.contains('!'));
        assert!(looks_like_email(&e));
    }

    #[test]
    fn patch_new_guest_entry_creates_the_file_and_preserves_other_users() {
        let dir = std::env::temp_dir().join("admin-guest-patch-test");
        std::fs::create_dir_all(&dir).unwrap();
        let p = dir.join("passkeys.json");
        std::fs::write(&p, br#"{"users":[{"email":"jason@example.com","user_id":"abc","keys":[{"id":"k1"}]}]}"#).unwrap();

        patch_new_guest_entry(&p, "guest-test-ab12@invite.local", "Test-1", 999999).unwrap();

        let text = std::fs::read_to_string(&p).unwrap();
        let v: serde_json::Value = serde_json::from_str(&text).unwrap();
        let users = v["users"].as_array().unwrap();
        assert_eq!(users.len(), 2, "the existing user must survive untouched");
        assert_eq!(users[0]["email"], "jason@example.com");
        assert_eq!(users[0]["keys"][0]["id"], "k1", "an existing user's keys must not be rewritten");
        let guest = users.iter().find(|u| u["email"] == "guest-test-ab12@invite.local").unwrap();
        assert_eq!(guest["guest"], true);
        assert_eq!(guest["account_expires"], 999999);
        assert_eq!(guest["label"], "Test-1");
        assert_eq!(guest["keys"].as_array().unwrap().len(), 0);
        std::fs::remove_file(&p).ok();
    }





    /// The form as apps_from_levels sees it: lvl_<app> -> the dropdown's value.
    fn levels(pairs: &[(&str, &str)]) -> impl Fn(&str) -> Option<String> {
        let m: std::collections::HashMap<String, String> =
            pairs.iter().map(|(a, l)| (format!("lvl_{a}"), l.to_string())).collect();
        move |k| m.get(k).cloned()
    }

    #[test]
    fn saving_keeps_grants_the_form_cannot_show() {
        let old = vec!["garden".to_string(), "recipe".to_string(), "pdf:view".to_string()];
        let got = keep_unlisted(&old, vec!["pdf:view".to_string()]);
        assert_eq!(got, vec!["pdf:view".to_string(), "garden".to_string()],
            "garden (not in ALL_APPS) survives; recipe (unticked) is removed");
    }

    #[test]
    fn choosing_a_subset_of_apps_stores_exactly_that_subset() {
        assert_eq!(apps_from_levels(levels(&[("mama", "full")])), vec!["mama".to_string()]);
    }

    #[test]
    fn choosing_full_for_every_app_stores_all_of_them_explicitly() {
        // NOT collapsed to empty. Person::apps_unrestricted, set to false by
        // the caller (people_apps) whenever this helper runs at all, is what
        // separates "every app chosen" from "never touched" -- see that
        // field's own doc comment for the bug this avoids: an empty Vec here
        // would be indistinguishable from a person nobody has ever narrowed.
        let all: Vec<(&str, &str)> = common::people::ALL_APPS.iter().map(|a| (*a, "full")).collect();
        let want: Vec<String> = common::people::ALL_APPS.iter().map(|a| a.to_string()).collect();
        assert_eq!(apps_from_levels(levels(&all)), want);
    }

    #[test]
    fn choosing_nothing_stores_an_empty_list() {
        // Paired with apps_unrestricted = false (set by the caller), this is
        // what "revoke everything" actually looks like on disk -- see
        // revoking_every_app_actually_refuses_every_app in common::people.
        assert_eq!(apps_from_levels(levels(&[])), Vec::<String>::new());
    }

    #[test]
    fn an_unknown_app_or_level_is_silently_dropped() {
        // Nothing on the page can submit these, but the form body is still
        // attacker-editable HTML -- a bogus app name or level must not get stored.
        let bogus = levels(&[("not-a-real-app", "full"), ("mama", "admin-please")]);
        assert_eq!(apps_from_levels(bogus), Vec::<String>::new());
    }
















    // ---- the example files shipped in Admin\ must paste in as-is ----------
    //
    // These are the files the README tells you to start from. If one of them
    // stops being a valid patch, the first thing anybody tries fails, and the
    // failure looks like the feature is broken rather than the example.
    //
    // The fixtures are copies of Admin\*.example.json. If you edit those, copy
    // them here too - a test against a stale copy proves nothing.




    // -------------------------------------------------------------------------
    //  The picture backlog: parsing what the two services hand back, and the
    //  approved-state filter that keeps a checked-off item off the list.
    // -------------------------------------------------------------------------








}
