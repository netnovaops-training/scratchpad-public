
#[tokio::test]
async fn an_invite_passkey_never_ends_once_the_guest_signs_up() {
    // Jason 2026-12-20: "after they start access ... keep it perpetual until I tell it". The invite's days only
    // limit an unused link; once its passkey is saved the account and that passkey have no end date. A nameless
    // visitor (not on the people list) stays a guest, so their pages stay limited.
    let dir = temp_dir("invite-perpetual");
    let st = app_state(&dir, true, false, true);
    let pk = st.passkeys.as_ref().unwrap();
    let created_at = common::people::now();
    let target_email = "guest-perpetual-test@invite.local";
    {
        let mut file = load(&pk.file).unwrap_or_default();
        file.users.push(UserKeys {
            email: target_email.to_string(),
            label: "Test".to_string(),
            guest: true,
            account_expires: created_at + 7 * 86400,
            ..Default::default()
        });
        save(&pk.file, &file).unwrap();
    }
    let code = "PERPETUAL000001";
    let mut store = common::guest_invite::Store::default();
    store.invites.push(common::guest_invite::Invite {
        code_hash: common::guest_invite::code_hash(code),
        target_email: target_email.to_string(),
        label: "Test".to_string(),
        days: 7,
        created: created_at,
        redeemed: false,
        redeemed_at: 0,
    });
    common::guest_invite::write(&pk.guest_invite_file, &store).unwrap();
    let r = invite_start(State(st.clone()), hdrs(Some(ORIGIN), None), json!({ "code": code }).to_string()).await;
    let (status, _, v) = read(r).await;
    assert_eq!(status, StatusCode::OK, "{v:?}");
    let mut dev = soft();
    assert_eq!(finish_enrol(&st, &mut dev, v, ORIGIN, None).await, StatusCode::OK);

    let file = load(&pk.file).unwrap();
    let u = file.user(target_email).expect("guest user must exist");
    assert_eq!(u.keys.len(), 1);
    assert_eq!(u.account_expires, 0, "the account must not end once they have signed up");
    assert_eq!(u.keys[0].expires, 0, "their passkey must not end either");
    assert!(u.guest, "a nameless visitor stays a guest (limited pages)");
    let mut later = load(&pk.file).unwrap();
    assert!(prune_expired(&mut later, created_at + 400 * 86400).is_empty(), "nothing is pruned a year later");
}
