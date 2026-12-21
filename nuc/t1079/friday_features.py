#!/usr/bin/env python3
"""friday_features.py - the "two new things" box in the Friday emails (T1079 step 3, autopilot 2026-11-28).

Owns ONE block of HTML (plus a plain-text twin) that weekly_family.py (Mom, Robin, Jason) and weekly_email.py (Casey)
drop into their letters. It holds:
  1. Passkeys: "Set up my passkey" -> https://example.com/auth/account. Signed out, that page shows the sign-in
     form and comes back to the account page after (checked 2026-11-28 in auth/src/passkeys.rs account_page:
     render_signin(..., "/auth/account", 401)). The account page's own button is literally "Add a passkey"
     (templates/account.html line 60), so the help line names that exact label.
     The .com is the only passkey host now (live auth-nuc env 2026-11-28: AUTH_PASSKEY_RP_ID=example.com,
     AUTH_PASSKEY_SUBDOMAINS=on), so the link never points at zapto (zapto stopped resolving 11-28, see T1080).
  2. Wellness emails: "Choose your wellness emails" -> /email/<their token>/wellness (wellness_prefs.py, T1079 step 1).
     The token comes from email_feedback.tokens(); it is in the email body only, never printed or logged here.

Full box until FULL_UNTIL (the 12-04 email and one more Friday); after that only one small "change your wellness
emails" line, so the letter does not grow every week. Default chosen by autopilot; change FULL_UNTIL to stop/extend.
Not done here: T1074 ("Press here" over the sign-in button) is a separate item; the help text describes the page as
it is today. Invites (T1079 step 5) decide who can actually sign in.

Test: test_friday_features.py (temp HOME, fake tokens, nothing sent).
"""
import datetime
from html import escape

import email_feedback

ACCOUNT = "https://example.com/auth/account"
FULL_UNTIL = "2026-12-11"  # last day the full box shows (Fridays 12-04 and... 12-11 inclusive)

# Wording per language. Robin's letter is in Korean (weekly_family.P["robin"]["lang"] == "ko"); everyone else English.
TEXT = {
    "en": {
        "head": "Two new things",
        "pk_title": "Sign in with your face or fingerprint",
        "pk_body": "A passkey lets you sign in to your page without a password. Your phone keeps it safe.",
        "pk_help": 'How: press the button, sign in once, then press "Add a passkey". Your phone asks for your face, '
                   "fingerprint or screen lock. That's it.",
        "pk_button": "Set up my passkey",
        "wl_title": "Wellness emails, only if you want them",
        "wl_body": "A short note with one small goal and a saying. You pick how often (every day, Mon/Wed/Fri, "
                   "Fridays, or never) and what time of day. Jason sees only a summary, never your words.",
        "wl_button": "Choose your wellness emails",
        "small": "Change your wellness emails",
    },
    "ko": {
        "head": "새로운 두 가지",
        "pk_title": "얼굴이나 지문으로 로그인",
        "pk_body": "패스키가 있으면 비밀번호 없이 내 페이지에 로그인할 수 있어. 휴대폰이 안전하게 보관해.",
        "pk_help": "방법: 버튼을 누르고 한 번 로그인한 다음 \"Add a passkey\"를 눌러. 휴대폰이 얼굴, 지문 또는 "
                   "화면 잠금을 물어보면 끝이야.",
        "pk_button": "내 패스키 만들기",
        "wl_title": "웰니스 메일, 원할 때만",
        "wl_body": "작은 목표 하나와 좋은 말 한 줄이 담긴 짧은 메일이야. 얼마나 자주 (매일, 월/수/금, 금요일, "
                   "받지 않기) 그리고 몇 시에 받을지 직접 골라. Jason은 요약만 보고, 네가 쓴 말은 절대 안 봐.",
        "wl_button": "웰니스 메일 고르기",
        "small": "웰니스 메일 바꾸기",
    },
}


def wellness_url(person: str) -> str:
    """The person's own /email/<token>/wellness link. Raises KeyError if they have no token (never shared)."""
    return f"{email_feedback.BASE}{email_feedback.tokens()[person]}/wellness"


def _btn(text: str, url: str, color: str) -> str:
    # Same look as letter.button (12px padding, 12px radius) but inline-block inside the box, so both buttons sit
    # under their own paragraph. 12px + ~20px line + 12px = ~44px tall: the phone tap-target size.
    return (f'<a href="{escape(url, quote=True)}" style="background:{color};color:#fff;text-decoration:none;'
            f'font-weight:600;padding:12px 22px;border-radius:12px;display:inline-block;margin-top:10px">'
            f'{escape(text)}</a>')


def full(today: datetime.date | None = None) -> bool:
    """True while the full two-part box should show (on or before FULL_UNTIL)."""
    return (today or datetime.date.today()).isoformat() <= FULL_UNTIL


def html(person: str, color: str, track: str, lang: str = "en", today: datetime.date | None = None) -> str:
    """One letter.row()-style <tr> for this person's Friday email: the full box until FULL_UNTIL, then one line.

    Returns "" (no row at all) if the person has no email token, so a new name in a letter can never crash a send."""
    t = TEXT.get(lang, TEXT["en"])
    try:
        wl = wellness_url(person)
    except KeyError:
        return ""
    if not full(today):
        return (f'<tr><td style="padding-top:16px;font-size:14px"><a href="{escape(wl, quote=True)}" '
                f'style="color:{color}">{escape(t["small"])}</a></td></tr>')
    inner = (f'<div style="font-size:13px;font-weight:600;color:{color}">{escape(t["head"])}</div>'
             f'<div style="margin-top:8px"><b>{escape(t["pk_title"])}</b><br>{escape(t["pk_body"])}</div>'
             f'<div style="font-size:14px;margin-top:4px">{escape(t["pk_help"])}</div>'
             + _btn(t["pk_button"], ACCOUNT, color)
             + f'<div style="margin-top:18px"><b>{escape(t["wl_title"])}</b><br>{escape(t["wl_body"])}</div>'
             + _btn(t["wl_button"], wl, color))
    return (f'<tr><td style="padding-top:24px"><div style="background:{track};border-radius:12px;'
            f'padding:16px 18px">{inner}</div></td></tr>')


def text(person: str, lang: str = "en", today: datetime.date | None = None) -> str:
    """Plain-text twin for the text/plain part (mail apps that show no HTML). "" if no token."""
    t = TEXT.get(lang, TEXT["en"])
    try:
        wl = wellness_url(person)
    except KeyError:
        return ""
    if not full(today):
        return f"{t['small']}: {wl}\n"
    return (f"{t['head']}\n\n{t['pk_title']}. {t['pk_body']}\n{t['pk_help']}\n{t['pk_button']}: {ACCOUNT}\n\n"
            f"{t['wl_title']}. {t['wl_body']}\n{t['wl_button']}: {wl}\n")
