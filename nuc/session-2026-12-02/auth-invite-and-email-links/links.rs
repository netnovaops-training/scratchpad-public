//! Email sign-in links ("magic links"), the fallback for a device that cannot make a passkey.
//!
//! Jason, 2026-12-02: "if the passkeys cannot take, offer email magic links as the way to offer
//! authorization for now." He chose: everyone EXCEPT the owner may use them (a hacked mailbox must not
//! reach the owner tools), and on the invite page a guest whose phone cannot make a passkey types an
//! email instead.
//!
//! THE RULES, and why each one is here:
//!   * A link works once and lives 15 minutes (LINK_LIFE). Only a SHA-256 of it is stored
//!     (email-links.json beside the passkey file), the same as recovery links, so a copy of the file
//!     is not a key.
//!   * Opening the link (GET) only shows a "Sign in" button; the POST from that button spends it.
//!     Mail scanners and link previews open links, and must not use them up.
//!   * The "send" page answers the same "check your email" whatever happened, and the lookup and the
//!     mail run after the answer, so nobody can probe which addresses have accounts.
//!   * Per address 3 a hour and per network 20 a hour, the recovery form's limits.
//!   * Asking again while a link is still live sends nothing new (a stranger typing someone's address
//!     must not be able to cancel the real link by asking for another).
//!   * Owners (AUTH_OWNER_EMAILS) never get one. Guests whose account has ended never get one.
//!   * Off switch: AUTH_MAGIC_LINKS=off. Then every route here says "not available".
//!
//! GUESTS. A guest account's own address is a made-up placeholder (guest-...@invite.local), so it
//! cannot receive mail. The invite page's email box records the guest's REAL address as a "contact"
//! here, in this file and not in people.json: the admin binary rewrites people.json from its own
//! struct and would silently drop a field it does not know. The contact is saved, and the invite is
//! spent, only when the guest opens the emailed link -- a mistyped address leaves the invite usable.
//!
//! OUTCOME 2026-12-02: built in the sandbox (~/sandbox/t-invite), e2e-tested there before going live.

use std::time::{Duration, Instant};

use askama::Template;
use axum::{
    extract::{Query, State},
    http::{HeaderMap, StatusCode},
    response::{Html, IntoResponse, Response},
    Json,
};
use serde::{Deserialize, Serialize};
use serde_json::json;
use std::sync::Arc;

use super::{client_ip, jerr, load_any, lock, notify, origin_ok, random_hex, save_any, token_hash, Passkeys};
use crate::AppState;

/// How long an emailed link works.
const LINK_LIFE: u64 = 15 * 60;

/// The file: live link hashes plus guest contact addresses.
#[derive(Serialize, Deserialize, Default)]
struct LinkFile {
    #[serde(default)]
    items: Vec<LinkItem>,
    #[serde(default)]
    contacts: Vec<Contact>,
}

#[derive(Serialize, Deserialize, Clone)]
struct LinkItem {
    /// The account the link signs in to (people.json email; a placeholder for a guest).
    account: String,
    /// Where it was sent.
    to: String,
    /// SHA-256 of the token; the token itself is only in the email.
    hash: String,
    expires: u64,
    /// Set when the link came from an invite page: the invite's code_hash. Opening the link then
    /// spends that invite and saves `to` as the guest's contact address.
    #[serde(default, skip_serializing_if = "String::is_empty")]
    invite: String,
}

#[derive(Serialize, Deserialize, Clone)]
struct Contact {
    account: String,
    email: String,
    added: u64,
}

/// On unless AUTH_MAGIC_LINKS says off.
fn enabled() -> bool {
    common::env_bool("AUTH_MAGIC_LINKS", true)
}

fn file_of(pk: &Passkeys) -> std::path::PathBuf {
    pk.file.with_file_name("email-links.json")
}

fn looks_like_email(e: &str) -> bool {
    let Some((user, host)) = e.split_once('@') else { return false };
    !user.is_empty() && host.contains('.') && !host.starts_with('.') && !host.ends_with('.')
        && e.len() <= 254 && !e.chars().any(|c| c.is_whitespace() || c.is_control())
        && !host.ends_with("invite.local")
}

#[derive(Template)]
#[template(path = "link.html")]
struct LinkTemplate {
    /// "ask", "sent", "use", "bad" or "off"
    mode: String,
    token: String,
    next: String,
    error: String,
}

fn page(mode: &str, token: &str, next: &str, error: &str, code: StatusCode) -> Response {
    let html = LinkTemplate {
        mode: mode.into(),
        token: token.into(),
        next: next.into(),
        error: error.into(),
    }
    .render()
    .unwrap_or_else(|_| "<h1>template error</h1>".into());
    (code, Html(html)).into_response()
}

#[derive(Deserialize)]
pub struct LinkQuery {
    #[serde(default)]
    t: String,
    #[serde(default)]
    next: String,
}

/// GET /link: the "email me a link" form, or (with ?t=) the page with the Sign in button.
/// Never spends anything.
pub async fn link_page(State(state): State<Arc<AppState>>, Query(q): Query<LinkQuery>) -> Response {
    let next = crate::safe_next(&q.next);
    if !enabled() || state.passkeys.is_none() {
        return page("off", "", &next, "", StatusCode::OK);
    }
    if q.t.is_empty() {
        page("ask", "", &next, "", StatusCode::OK)
    } else {
        page("use", &q.t, &next, "", StatusCode::OK)
    }
}

/// POST /link/send (form: email, next). Always the same "sent" page.
pub async fn link_send(State(state): State<Arc<AppState>>, headers: HeaderMap, body: String) -> Response {
    let next = crate::safe_next(&crate::form_field(&body, "next").unwrap_or_default());
    let Some(pk) = state.passkeys.as_ref().filter(|_| enabled()) else {
        return page("off", "", &next, "", StatusCode::OK);
    };
    if !origin_ok(pk, &headers) {
        return page("ask", "", &next, "That request did not come from this site's own page. Reload and try again.",
                    StatusCode::FORBIDDEN);
    }
    let typed = common::people::normalise(&crate::form_field(&body, "email").unwrap_or_default());
    if !looks_like_email(&typed) {
        return page("ask", "", &next, "Type your email address.", StatusCode::BAD_REQUEST);
    }
    let sent = || page("sent", "", &next, "", StatusCode::OK);
    let now = Instant::now();
    {
        let hour = Duration::from_secs(3600);
        let mut l = lock(&pk.limits);
        let (per_address, per_ip) = (format!("link:{typed}"), format!("link-ip:{}", client_ip(&headers)));
        if l.blocked(&per_address, 3, hour, now).is_some() || l.blocked(&per_ip, 20, hour, now).is_some() {
            tracing::info!(email = %typed, "sign-in link asked too often; not sending");
            return sent();
        }
        l.record(&per_address, now);
        l.record(&per_ip, now);
    }
    let st = state.clone();
    let nx = next.clone();
    tokio::spawn(async move { send_job(&st, &typed, &nx) });
    sent()
}

/// Which account an address may sign in to by email, if any.
fn account_for(state: &AppState, pk: &Passkeys, typed: &str) -> Option<String> {
    let people = crate::people(state);
    let usable = |acct: &str| {
        common::people::find(&people, acct).is_some()
            && !pk.owners.iter().any(|o| o == acct)
            && !super::account_ended(state, acct)
    };
    if pk.owners.iter().any(|o| o == typed) {
        return None;
    }
    if !typed.ends_with("@invite.local") && usable(typed) {
        return Some(typed.to_string());
    }
    let f: LinkFile = load_any(&file_of(pk)).ok()?;
    f.contacts.iter().find(|c| c.email == typed).map(|c| c.account.clone()).filter(|a| usable(a))
}

/// Make and store a link; None when one is already live for this account or the file is unreadable.
fn issue(pk: &Passkeys, account: &str, to: &str, invite: &str) -> Option<String> {
    let now = common::people::now();
    let _g = lock(&pk.link_lock);
    let path = file_of(pk);
    let Ok(mut f) = load_any::<LinkFile>(&path) else {
        tracing::error!("email-links.json does not parse; no link sent");
        return None;
    };
    f.items.retain(|i| now < i.expires);
    if f.items.iter().any(|i| i.account == account && i.to == to) {
        tracing::info!(email = %to, "a sign-in link is already outstanding; not sending another");
        return None;
    }
    let token = random_hex(32);
    f.items.push(LinkItem {
        account: account.into(),
        to: to.into(),
        hash: token_hash(&token),
        expires: now + LINK_LIFE,
        invite: invite.into(),
    });
    if let Err(e) = save_any(&path, &f) {
        tracing::error!("could not write email-links.json: {e}");
        return None;
    }
    Some(token)
}

fn mail_link(pk: &Passkeys, to: &str, token: &str, next: &str) {
    let mut url = format!("{}/link?t={token}", pk.link_base);
    if next != "/" {
        url.push_str("&next=");
        url.push_str(&urlencoding_min(next));
    }
    notify(
        to,
        "Your sign-in link",
        format!(
            "Open this link to sign in:\n\n    {url}\n\n\
             It works once and expires in 15 minutes.\n\n\
             If you did not ask for this, ignore this message. Nothing has changed.\n"
        ),
    );
}

/// Just enough percent-encoding for a same-site path in a query value.
fn urlencoding_min(s: &str) -> String {
    s.bytes()
        .map(|b| match b {
            b'A'..=b'Z' | b'a'..=b'z' | b'0'..=b'9' | b'-' | b'_' | b'.' | b'~' | b'/' => (b as char).to_string(),
            _ => format!("%{b:02X}"),
        })
        .collect()
}

fn send_job(state: &AppState, typed: &str, next: &str) {
    let Some(pk) = state.passkeys.as_ref() else { return };
    let Some(account) = account_for(state, pk, typed) else {
        tracing::info!(email = %typed, "sign-in link asked for an address with no usable account");
        return;
    };
    if let Some(token) = issue(pk, &account, typed, "") {
        tracing::info!(email = %typed, "sign-in link sent");
        mail_link(pk, typed, &token, next);
    }
}

/// POST /link (form: t, next): spend the link and sign in.
pub async fn link_use(State(state): State<Arc<AppState>>, headers: HeaderMap, body: String) -> Response {
    let next = crate::safe_next(&crate::form_field(&body, "next").unwrap_or_default());
    let Some(pk) = state.passkeys.as_ref().filter(|_| enabled()) else {
        return page("off", "", &next, "", StatusCode::OK);
    };
    if !origin_ok(pk, &headers) {
        return page("bad", "", &next, "That request did not come from this site's own page.", StatusCode::FORBIDDEN);
    }
    let now_i = Instant::now();
    let try_key = format!("link-try:{}", client_ip(&headers));
    if lock(&pk.limits).blocked(&try_key, 20, Duration::from_secs(300), now_i).is_some() {
        return page("bad", "", &next, "Too many tries. Wait a few minutes.", StatusCode::TOO_MANY_REQUESTS);
    }
    let token = crate::form_field(&body, "t").unwrap_or_default();
    let now = common::people::now();
    // Spend it under the lock; removed whether or not it was still fresh.
    let item = {
        let _g = lock(&pk.link_lock);
        let path = file_of(pk);
        let Ok(mut f) = load_any::<LinkFile>(&path) else {
            return page("bad", "", &next, "Email sign-in is not working right now. Tell Jason.",
                        StatusCode::INTERNAL_SERVER_ERROR);
        };
        let h = token_hash(&token);
        let pos = f.items.iter().position(|i| i.hash == h);
        let item = pos.map(|p| f.items.remove(p));
        f.items.retain(|i| now < i.expires);
        if item.is_some() {
            if let Err(e) = save_any(&path, &f) {
                tracing::error!("could not write email-links.json: {e}");
            }
        }
        item.filter(|i| now < i.expires)
    };
    let Some(item) = item else {
        lock(&pk.limits).record(&try_key, now_i);
        return page("bad", "", &next, "That link has expired or was already used. Ask for a new one.",
                    StatusCode::BAD_REQUEST);
    };
    // The account rules again, at the moment of use.
    let people = crate::people(&state);
    if common::people::find(&people, &item.account).is_none()
        || pk.owners.iter().any(|o| *o == item.account)
        || super::account_ended(&state, &item.account)
    {
        return page("bad", "", &next, "That account can't sign in this way. Ask Jason.", StatusCode::FORBIDDEN);
    }
    if !item.invite.is_empty() {
        if let Err(m) = finish_invite(pk, &item) {
            return page("bad", "", &next, m, StatusCode::BAD_REQUEST);
        }
    }
    tracing::info!(email = %item.account, to = %item.to, "signed in with an email link");
    crate::issue_session(&state, &item.account, &next)
}

/// The invite behind an invite-page link: spend it now, and keep the address as the guest's contact.
fn finish_invite(pk: &Passkeys, item: &LinkItem) -> Result<(), &'static str> {
    let now = common::people::now();
    {
        let _ig = lock(&pk.guest_invite_lock);
        let mut store = common::guest_invite::read(&pk.guest_invite_file);
        let Some(inv) = store.invites.iter_mut().find(|i| i.code_hash == item.invite) else {
            return Err("That invite is gone. Ask whoever sent it for a new one.");
        };
        if inv.redeemed {
            return Err("That invite was already used. Ask whoever sent it for a new one.");
        }
        inv.redeemed = true;
        inv.redeemed_at = now;
        let label = inv.label.clone();
        if let Err(e) = common::guest_invite::write(&pk.guest_invite_file, &store) {
            tracing::error!("could not write the guest-invites file: {e}");
            return Err("Could not finish that. Try the link again.");
        }
        for o in &pk.owners {
            notify(o, &format!("{label} set up email sign-in"),
                   format!("{label} could not make a passkey, so they chose email sign-in with {}.\n\
                            They can now sign in by asking for a link at the sign-in page.\n", item.to));
        }
    }
    let _g = lock(&pk.link_lock);
    let path = file_of(pk);
    if let Ok(mut f) = load_any::<LinkFile>(&path) {
        f.contacts.retain(|c| c.account != item.account);
        f.contacts.push(Contact { account: item.account.clone(), email: item.to.clone(), added: now });
        if let Err(e) = save_any(&path, &f) {
            tracing::error!("could not save the guest's contact address: {e}");
        }
    }
    tracing::info!(email = %item.account, "guest invite redeemed by email link");
    Ok(())
}

#[derive(Deserialize)]
pub struct InviteEmail {
    code: String,
    email: String,
}

/// POST /invite/email (JSON {code, email}) from the invite page when the device can't make a passkey.
/// Sends a link to the typed address; the invite is spent only when that link is opened.
pub async fn invite_email(State(state): State<Arc<AppState>>, headers: HeaderMap, body: String) -> Response {
    let Some(pk) = state.passkeys.as_ref().filter(|_| enabled()) else {
        return jerr(StatusCode::SERVICE_UNAVAILABLE, "Email sign-in is switched off. Ask whoever sent the link.");
    };
    if !origin_ok(pk, &headers) {
        return jerr(StatusCode::FORBIDDEN, "That request did not come from this site's own page.");
    }
    let now = Instant::now();
    let try_key = format!("invite-email:{}", client_ip(&headers));
    {
        let mut l = lock(&pk.limits);
        if l.blocked(&try_key, 5, Duration::from_secs(3600), now).is_some() {
            return jerr(StatusCode::TOO_MANY_REQUESTS, "Too many tries. Wait a while, or ask whoever sent the link.");
        }
        l.record(&try_key, now);
    }
    let Ok(b) = serde_json::from_str::<InviteEmail>(&body) else {
        return jerr(StatusCode::BAD_REQUEST, "That did not look right. Try again.");
    };
    let typed = common::people::normalise(&b.email);
    if !looks_like_email(&typed) {
        return jerr(StatusCode::BAD_REQUEST, "Type the email address you want to sign in with.");
    }
    let (account, code_hash) = {
        let _ig = lock(&pk.guest_invite_lock);
        let store = common::guest_invite::read(&pk.guest_invite_file);
        let Some(inv) = common::guest_invite::peek(&store, &b.code) else {
            return jerr(StatusCode::BAD_REQUEST,
                        "That invite link has already been used or has expired. Ask whoever sent it for a new one.");
        };
        (inv.target_email.clone(), inv.code_hash.clone())
    };
    // The address must not already belong to someone else here, or signing in with it would reach them.
    let people = crate::people(&state);
    let taken_by_person = common::people::find(&people, &typed).is_some() || pk.owners.iter().any(|o| *o == typed);
    let taken_by_guest = load_any::<LinkFile>(&file_of(pk))
        .map(|f| f.contacts.iter().any(|c| c.email == typed && c.account != account))
        .unwrap_or(false);
    if taken_by_person || taken_by_guest {
        return jerr(StatusCode::CONFLICT, "That address is already used by another account here. Use a different one.");
    }
    if super::account_ended(&state, &account) || common::people::find(&people, &account).is_none() {
        return jerr(StatusCode::BAD_REQUEST, "This invite's account has ended. Ask whoever sent it for a new one.");
    }
    match issue(pk, &account, &typed, &code_hash) {
        Some(token) => {
            tracing::info!(email = %account, to = %typed, "invite: email sign-in link sent");
            mail_link(pk, &typed, &token, "/");
            Json(json!({ "ok": true })).into_response()
        }
        None => jerr(StatusCode::TOO_MANY_REQUESTS,
                     "A link was already sent to that address. Check your email (and spam), or wait 15 minutes."),
    }
}
