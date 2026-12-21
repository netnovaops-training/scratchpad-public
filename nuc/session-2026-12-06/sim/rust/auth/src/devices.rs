//! =========================================================================
//!  "Where am I signed in?" -- one row per sign-in session (sid), with a
//!  Sign out button each (T1053 part 2, 2026-11-26).
//!
//!  WHY. Jason asked (11-26) to "detect a host": tell which device a session
//!  is on, and whether it runs in a VM or a private tab. A web page cannot
//!  see a VM, a private tab or a screenshot (browsers block that on purpose),
//!  so this does the part that IS knowable: which browser, from which
//!  address, on which network (home, Tailscale, internet), last seen when.
//!  Anything unexpected in the list is one press from signed out.
//!
//!  HOW. /verify (every protected request, Caddy forward_auth) calls touch()
//!  with the session id from the cookie. The bridge copies the same sid into
//!  subdomain cookies (bridge.rs), so a browser using the main site AND Abyss
//!  is one row, not two. Writes are throttled (TOUCH_EVERY) so a page with 40
//!  thumbnails does not rewrite the file 40 times.
//!
//!  NOT A SECURITY BOUNDARY. The browser name is the User-Agent, which the
//!  browser chooses. It is a label to help a person recognise their own
//!  devices; the passkey and the signed cookie are what keep people out.
//! =========================================================================

use std::collections::HashMap;
use std::path::Path;

use serde::{Deserialize, Serialize};

/// Seconds between "last seen" rewrites for the same session and address.
pub const TOUCH_EVERY: u64 = 300;

#[derive(Serialize, Deserialize, Clone, Debug, Default)]
pub struct Device {
    pub email: String,
    /// The User-Agent, cut to 300 chars (it is shown, never trusted).
    pub ua: String,
    pub ip: String,
    /// The last host this session was used on (main site or a subdomain).
    pub host: String,
    pub first: u64,
    pub last: u64,
    /// When the cookie itself expires; after that the row is pruned.
    pub until: u64,
}

fn load(path: &Path) -> HashMap<String, Device> {
    std::fs::read(path)
        .ok()
        .and_then(|b| serde_json::from_slice(&b).ok())
        .unwrap_or_default()
}

fn save(path: &Path, m: &HashMap<String, Device>, tag: &str) -> std::io::Result<()> {
    if let Some(p) = path.parent() {
        std::fs::create_dir_all(p)?;
    }
    // A temp name per writer: two requests touching at the same instant must
    // not rename each other's half-written file.
    let tmp = path.with_extension(format!("{}.tmp", &tag[..tag.len().min(12)]));
    std::fs::write(&tmp, serde_json::to_vec_pretty(m).unwrap_or_default())?;
    std::fs::rename(&tmp, path)
}

/// Record that session `sid` was just used. Writes only when the row is new,
/// the address or host changed, or TOUCH_EVERY passed since the last write.
#[allow(clippy::too_many_arguments)]
pub fn touch(
    path: &Path,
    sid: &str,
    email: &str,
    ua: &str,
    ip: &str,
    host: &str,
    until: u64,
    now: u64,
) -> std::io::Result<()> {
    if sid.is_empty() {
        return Ok(()); // a pre-sid cookie cannot be listed or signed out alone
    }
    let mut m = load(path);
    if let Some(d) = m.get(sid) {
        if d.ip == ip && d.host == host && now < d.last + TOUCH_EVERY {
            return Ok(());
        }
    }
    m.retain(|_, d| d.until > now);
    let first = m.get(sid).map(|d| d.first).unwrap_or(now);
    m.insert(
        sid.to_string(),
        Device {
            email: email.to_string(),
            ua: ua.chars().take(300).collect(),
            ip: ip.to_string(),
            host: host.to_string(),
            first,
            last: now,
            until,
        },
    );
    save(path, &m, sid)
}

/// Drop a row (after its session was signed out).
pub fn forget(path: &Path, sid: &str) -> std::io::Result<()> {
    let mut m = load(path);
    if m.remove(sid).is_some() {
        save(path, &m, sid)?;
    }
    Ok(())
}

/// The row for one sid, if it belongs to `email` (the ownership check the
/// per-row sign-out needs: nobody may sign out a session that is not theirs).
pub fn get_owned(path: &Path, sid: &str, email: &str) -> Option<Device> {
    load(path).remove(sid).filter(|d| d.email == email)
}

/// This person's live sessions, most recently used first.
pub fn for_email(path: &Path, email: &str, now: u64) -> Vec<(String, Device)> {
    let mut v: Vec<_> = load(path)
        .into_iter()
        .filter(|(_, d)| d.email == email && d.until > now)
        .collect();
    v.sort_by(|a, b| b.1.last.cmp(&a.1.last));
    v
}

/// Which network an address is on, in words.
pub fn network(ip: &str) -> &'static str {
    match ip.parse::<std::net::IpAddr>() {
        Ok(std::net::IpAddr::V4(v4)) => {
            let o = v4.octets();
            if o[0] == 100 && (64..128).contains(&o[1]) {
                "Tailscale"
            } else if v4.is_private() || v4.is_loopback() {
                "home network"
            } else {
                "internet"
            }
        }
        Ok(std::net::IpAddr::V6(v6)) => {
            // fd7a:115c:a1e0::/48 is Tailscale's IPv6 range.
            let s = v6.segments();
            if s[0] == 0xfd7a && s[1] == 0x115c && s[2] == 0xa1e0 {
                "Tailscale"
            } else if v6.is_loopback() || (s[0] & 0xfe00) == 0xfc00 {
                "home network"
            } else {
                "internet"
            }
        }
        Err(_) => "unknown network",
    }
}

/// "Safari on iPhone", "Chrome on Windows"... from the User-Agent.
/// Brave sends Chrome's User-Agent on purpose, so it reads as Chrome.
pub fn browser_label(ua: &str) -> String {
    let os = if ua.contains("iPhone") {
        "iPhone"
    } else if ua.contains("iPad") {
        "iPad"
    } else if ua.contains("Android") {
        "Android"
    } else if ua.contains("Windows") {
        "Windows"
    } else if ua.contains("Mac OS X") || ua.contains("Macintosh") {
        "Mac"
    } else if ua.contains("Linux") {
        "Linux"
    } else {
        "unknown device"
    };
    // Order matters: Edge and Opera also say "Chrome"; Chrome also says "Safari".
    let browser = if ua.contains("Edg/") {
        "Edge"
    } else if ua.contains("OPR/") {
        "Opera"
    } else if ua.contains("SamsungBrowser") {
        "Samsung Internet"
    } else if ua.contains("Firefox/") || ua.contains("FxiOS") {
        "Firefox"
    } else if ua.contains("CriOS") || ua.contains("Chrome/") {
        "Chrome or Brave"
    } else if ua.contains("Safari/") {
        "Safari"
    } else {
        "a browser"
    };
    format!("{browser} on {os}")
}

#[cfg(test)]
mod tests {
    use super::*;

    fn tmp() -> std::path::PathBuf {
        std::env::temp_dir()
            .join(format!("dev-test-{}", crate::sessions::new_sid()))
            .join("devices.json")
    }

    #[test]
    fn touch_lists_throttles_and_forgets() {
        let f = tmp();
        touch(&f, "s1", "a@x", "UA", "100.64.0.18", "h", 9999, 100).unwrap();
        touch(&f, "s2", "b@x", "UA", "1.2.3.4", "h", 9999, 100).unwrap();
        let rows = for_email(&f, "a@x", 150);
        assert_eq!(rows.len(), 1, "only this person's sessions");
        // Same address within TOUCH_EVERY: no rewrite, last stays 100.
        touch(&f, "s1", "a@x", "UA", "100.64.0.18", "h", 9999, 200).unwrap();
        assert_eq!(for_email(&f, "a@x", 250)[0].1.last, 100);
        // New address: rewritten at once, first kept.
        touch(&f, "s1", "a@x", "UA", "5.6.7.8", "h", 9999, 210).unwrap();
        let d = &for_email(&f, "a@x", 250)[0].1;
        assert_eq!((d.first, d.last, d.ip.as_str()), (100, 210, "5.6.7.8"));
        assert!(get_owned(&f, "s1", "b@x").is_none(), "not b's session");
        forget(&f, "s1").unwrap();
        assert!(for_email(&f, "a@x", 250).is_empty());
        assert!(for_email(&f, "a@x", 99999).is_empty(), "expired rows hidden");
        std::fs::remove_dir_all(f.parent().unwrap()).ok();
    }

    /// The per-row Sign out ends that session only, and refuses a session
    /// that belongs to someone else (the ownership check).
    #[tokio::test]
    async fn signout_device_ends_one_own_session_only() {
        use crate::passkeys::tests::{app_state, hdrs, temp_dir, EMAIL};
        use axum::extract::State;
        let dir = temp_dir("signout-device");
        let st = app_state(&dir, false, false, true);
        let mk = |sid: &str| {
            let list = crate::people(&st);
            let p = common::people::find(&list, EMAIL).unwrap();
            crate::make_cookie_value(&st, EMAIL, &p.hash, sid)
        };
        let (s_phone, s_pc) = (crate::sessions::new_sid(), crate::sessions::new_sid());
        let (phone, pc) = (mk(&s_phone), mk(&s_pc));
        let far = crate::now() + 86400;
        touch(&st.devices_file, &s_phone, EMAIL, "UA", "1.2.3.4", "h", far, crate::now()).unwrap();
        touch(&st.devices_file, &s_pc, EMAIL, "UA", "100.64.0.18", "h", far, crate::now()).unwrap();
        touch(&st.devices_file, "theirs", "other@x", "UA", "1.1.1.1", "h", far, crate::now()).unwrap();

        let form = |sid: &str| {
            let mut m = std::collections::HashMap::new();
            m.insert("sid".to_string(), sid.to_string());
            axum::Form(m)
        };
        // From the PC, sign out somebody else's session: refused.
        let r = crate::signout_device(State(st.clone()), hdrs(None, Some(&format!("sso={pc}"))), form("theirs")).await;
        assert_eq!(r.status(), axum::http::StatusCode::NOT_FOUND);
        // From the PC, sign out the phone: phone ends, PC stays.
        let r = crate::signout_device(State(st.clone()), hdrs(None, Some(&format!("sso={pc}"))), form(&s_phone)).await;
        assert!(r.status().is_redirection());
        assert!(crate::read_cookie_value(&st, &phone).is_none(), "phone signed out");
        assert!(crate::read_cookie_value(&st, &pc).is_some(), "PC untouched");
        assert_eq!(for_email(&st.devices_file, EMAIL, crate::now()).len(), 1);
        std::fs::remove_dir_all(&dir).ok();
    }

    #[test]
    fn empty_sid_is_never_recorded() {
        let f = tmp();
        touch(&f, "", "a@x", "UA", "1.1.1.1", "h", 9999, 1).unwrap();
        assert!(!f.exists());
    }

    #[test]
    fn networks_and_browsers_in_words() {
        assert_eq!(network("100.64.0.13"), "Tailscale");
        assert_eq!(network("192.168.1.20"), "home network");
        assert_eq!(network("8.8.8.8"), "internet");
        assert_eq!(network("100.200.1.1"), "internet", "100.128+ is not Tailscale");
        assert_eq!(network("fd7a:115c:a1e0::1"), "Tailscale");
        let iphone = "Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.0 Mobile/15E148 Safari/604.1";
        assert_eq!(browser_label(iphone), "Safari on iPhone");
        let chrome = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36";
        assert_eq!(browser_label(chrome), "Chrome or Brave on Windows");
        let edge = "Mozilla/5.0 (Windows NT 10.0) AppleWebKit/537.36 Chrome/131.0 Safari/537.36 Edg/131.0";
        assert_eq!(browser_label(edge), "Edge on Windows");
    }
}
