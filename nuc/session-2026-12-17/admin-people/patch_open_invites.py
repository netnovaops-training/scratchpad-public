"""Admin People: list open invite links with a Copy button (Jason 12-17: "give me a way to see invite codes that have
not expired ... the whole address or a copy to clipboard button"). Links go to their OWN file next to the invites
(guest-invite-links.json): the auth service never reads or rewrites it, so no auth rebuild is needed and an older auth
binary cannot drop the field. Used or expired links are pruned every time the page renders.
usage: patch_open_invites.py RUST_DIR   (each replacement must match exactly once)"""
import sys, pathlib
root = pathlib.Path(sys.argv[1]) / "admin"
m = root / "src/main.rs"; t = m.read_text(encoding="utf-8")
R = [
# 1. state field
("""    guest_invites_file: PathBuf,
    /// The auth service's own passkeys.json.""",
"""    guest_invites_file: PathBuf,
    /// Full links of invites that are still open, so Admin can show and copy them again (Jason 12-17). Its own
    /// file, admin-only: auth never touches it. See OpenLink / open_invites below. Holding a live link here is a
    /// deliberate trade-off Jason chose ("copy into Pass too"); used or expired links are deleted on every render.
    invite_links_file: PathBuf,
    /// The auth service's own passkeys.json."""),
# 2. state init + zapto default
("""            common::env_or("ADMIN_GUEST_INVITES_FILE", "/data/auth/guest-invites.json")),""",
"""            common::env_or("ADMIN_GUEST_INVITES_FILE", "/data/auth/guest-invites.json")),
        invite_links_file: PathBuf::from(
            common::env_or("ADMIN_INVITE_LINKS_FILE", "/data/auth/guest-invite-links.json")),"""),
("""            "ADMIN_INVITE_LINK_BASE", "https://example.org/auth"),""",
"""            "ADMIN_INVITE_LINK_BASE", "https://example.com/auth"),   // zapto.org is dead (12-17)"""),
# 3. template fields
("""    fresh_app_checks: Vec<AppCheck>,
    /// The looks a start page can wear""",
"""    fresh_app_checks: Vec<AppCheck>,
    /// Invites not yet used and not expired, with their full link (Copy button on the page).
    open_invites: Vec<OpenInviteView>,
    /// The looks a start page can wear"""),
# 4. render: build list
("""    let html = PeopleTemplate {
        base: base.to_string(),
        fresh_app_checks,""",
"""    let open_invites = open_invites(state);
    let html = PeopleTemplate {
        base: base.to_string(),
        fresh_app_checks,
        open_invites,"""),
# 5. mint: remember the link
("""    tracing::info!(label = %label, days, "admin: guest invite minted");
    let link = format!("{}/invite?c={}", state.invite_link_base.trim_end_matches('/'), code);""",
"""    tracing::info!(label = %label, days, "admin: guest invite minted");
    let link = format!("{}/invite?c={}", state.invite_link_base.trim_end_matches('/'), code);
    // Keep the full link so the "Open invite links" list can show it again. A failure here only loses the
    // re-copy convenience (the link is still in the message below), so it is logged, not fatal.
    let mut links = read_links(&state.invite_links_file);
    links.push(OpenLink { code_hash: common::guest_invite::code_hash(&code), label: label.clone(), link: link.clone() });
    if let Err(e) = write_links(&state.invite_links_file, &links) {
        tracing::error!("could not save the invite link for the open list: {e}");
    }"""),
# 6. helpers before render_people
("""fn render_people(state: &AppState, base: &str, csrf: &str, flash: &str, ok: bool) -> Response {""",
"""/// One remembered invite link (guest-invite-links.json). Keyed by the same code hash as guest-invites.json.
#[derive(Debug, Clone, serde::Serialize, serde::Deserialize)]
struct OpenLink {
    code_hash: String,
    label: String,
    link: String,
}

/// A row of the "Open invite links" panel.
struct OpenInviteView {
    label: String,
    link: String,
    expires_label: String,
}

fn read_links(path: &Path) -> Vec<OpenLink> {
    std::fs::read_to_string(path).ok().and_then(|t| serde_json::from_str(&t).ok()).unwrap_or_default()
}

fn write_links(path: &Path, links: &[OpenLink]) -> std::io::Result<()> {
    let text = serde_json::to_string_pretty(links)
        .map_err(|e| std::io::Error::new(std::io::ErrorKind::InvalidData, e))?;
    let tmp = path.with_extension("json.tmp");
    std::fs::write(&tmp, text)?;
    std::fs::rename(&tmp, path)
}

/// Invites still usable: on file, not redeemed, and created + days still ahead. Links of anything else are
/// dropped from guest-invite-links.json here, so a used or expired link never sits on disk past the next visit.
fn open_invites(state: &AppState) -> Vec<OpenInviteView> {
    let store = common::guest_invite::read(&state.guest_invites_file);
    let now = common::people::now();
    let links = read_links(&state.invite_links_file);
    let mut keep = Vec::new();
    let mut rows = Vec::new();
    for l in &links {
        let Some(inv) = store.invites.iter().find(|i| i.code_hash == l.code_hash) else { continue };
        let ends = inv.created + inv.days * 86_400;
        if inv.redeemed || ends <= now {
            continue;
        }
        keep.push(l.clone());
        rows.push(OpenInviteView { label: l.label.clone(), link: l.link.clone(), expires_label: unix_date(ends) });
    }
    if keep.len() != links.len() {
        if let Err(e) = write_links(&state.invite_links_file, &keep) {
            tracing::error!("could not prune used or expired invite links: {e}");
        }
    }
    rows
}

fn render_people(state: &AppState, base: &str, csrf: &str, flash: &str, ok: bool) -> Response {"""),
]
for a, b in R:
    n = t.count(a)
    if n != 1: sys.exit(f"main.rs: {n} matches for: {a[:80]!r}")
    t = t.replace(a, b)
m.write_text(t, encoding="utf-8")

h = root / "templates/people.html"; s = h.read_text(encoding="utf-8")
H = [
("""  <div class="panel">
    <h2>Accounts ({{ people.len() }})</h2>""",
"""  <div class="panel">
    <h2>Open invite links ({{ open_invites.len() }})</h2>
    <p class="sub" style="margin:.35rem 0 .9rem">Invites not used yet and not expired. Copy one as often as you
      like; it still works only once. Used or expired links drop off this list by themselves.</p>
    {% if open_invites.is_empty() %}
      <p class="fine">None open. Links made before 17 Dec 2026 can't be shown again (only a fingerprint was kept).</p>
    {% endif %}
    {% for o in open_invites %}
    <div class="row" style="align-items:center;gap:.5rem;margin:.4rem 0">
      <b style="min-width:7rem">{{ o.label }}</b>
      <input type="text" readonly value="{{ o.link }}" aria-label="Invite link for {{ o.label }}" style="flex:1;min-width:12rem">
      <button type="button" class="copy-link" data-link="{{ o.link }}">Copy</button>
      <span class="fine">until {{ o.expires_label }}</span>
    </div>
    {% endfor %}
  </div>

  <div class="panel">
    <h2>Accounts ({{ people.len() }})</h2>"""),
("""</script>""",
"""// Open invite links: Copy button (12-17). Clipboard API, with select + execCommand as the fallback.
document.addEventListener("click", (e) => {
  const b = e.target.closest(".copy-link"); if (!b) return;
  const done = () => { const t = b.textContent; b.textContent = "Copied"; setTimeout(() => { b.textContent = t; }, 1500); };
  if (navigator.clipboard && window.isSecureContext) { navigator.clipboard.writeText(b.dataset.link).then(done, () => {}); return; }
  const i = b.previousElementSibling; i.select(); document.execCommand("copy"); done();
});
</script>"""),
]
for a, b in H:
    n = s.count(a)
    if n != 1: sys.exit(f"people.html: {n} matches for: {a[:80]!r}")
    s = s.replace(a, b)
h.write_text(s, encoding="utf-8")
print("patched")
