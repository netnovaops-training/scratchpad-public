"""Small .md context files from a header dataset (12-22, Jason: "keep the information small ... so it can learn,
grow, gain experience and context from everyone's background ... quickly ... from MD files").

Input: a mail_headers.py sqlite db (headers only, no bodies). Output under <out>/ :
  contacts/<name>.md  one per real contact (someone the owner wrote to, or who sent 2+ non-bulk mails); ~10 lines
  threads/<date>-<subject>.md  one per real conversation (2+ messages, or the owner took part); ~10 lines
  months/<YYYY-MM>.md  one timeline page per month; <= 25 lines
  newsletters.md  every bulk sender on one page (count + last date), instead of a page each
  index.md  what is here and how many
Small on purpose: subjects are cut to 80 chars, at most 6 subject lines per contact / 8 messages per thread.
Usage: headers_md.py --db jason-headers.db --owner user3@example.com --name Jason --out "<All-Documents>/Jason email index"
       (several --db for one person: Mom's Yahoo + Gmail)
"""
import argparse
import collections
import re
import sqlite3
from pathlib import Path

BULK_WHY = {"one-off nobody answered"}


def slug(s, n=60):
    return re.sub(r"[^A-Za-z0-9]+", "-", s).strip("-")[:n] or "untitled"


def short(s, n=80):
    s = re.sub(r"\s+", " ", s or "").strip()
    return s if len(s) <= n else s[: n - 1] + "…"


def norm_subj(s):
    return re.sub(r"^((re|fw|fwd|aw)\s*:\s*)+", "", (s or "").strip(), flags=re.I).strip().lower()


def load(dbs):
    rows = []
    for d in dbs:
        c = sqlite3.connect(d)
        c.row_factory = sqlite3.Row
        cols = [r[1] for r in c.execute("pragma table_info(headers)")]
        for r in c.execute("select * from headers"):
            x = dict(r)
            x.setdefault("to_addrs", "")
            x.setdefault("cc_addrs", "")
            x["src"] = Path(d).stem
            rows.append(x)
        _ = cols
    return [r for r in rows if r.get("date")]


def machine(a):
    """Addresses no person reads: unsubscribe/bounce robots and long random local parts."""
    local = a.split("@")[0]
    return bool(re.search(r"unsub|bounce|no-?reply|donotreply|mailer-daemon", a) or len(local) > 32)


def bulk(r):
    return bool(r["list_unsub"] or r["list_id"] or r["precedence"] in ("bulk", "list", "junk") or
                r["auto_submitted"] not in ("", "no") or re.search(r"no-?reply|donotreply|notification", r["from_addr"]))


def build(rows, owner, name, out):
    owners = {o.lower() for o in owner}
    for r in rows:
        r["mine"] = int(r["from_addr"] in owners)
    out = Path(out)
    for sub in ("contacts", "threads", "months"):
        (out / sub).mkdir(parents=True, exist_ok=True)

    # contacts: people I wrote to + people who wrote me 2+ personal mails
    wrote_to = collections.Counter()
    for r in rows:
        if r["mine"]:
            for a in (r["to_addrs"] + "," + r["cc_addrs"]).split(","):
                if "@" in a and a not in owners and not machine(a):
                    wrote_to[a] += 1
    got = collections.defaultdict(list)
    names = {}
    for r in rows:
        if not r["mine"] and r["from_addr"]:
            got[r["from_addr"]].append(r)
            if r["from_name"]:
                names[r["from_addr"]] = r["from_name"].strip('" ')
    news = collections.Counter()
    news_last = {}
    contacts = 0
    for a in set(wrote_to) | set(got):
        mails = got.get(a, [])
        personal = [m for m in mails if not bulk(m)]
        if not wrote_to[a] and len(personal) < 2:
            if mails and bulk(mails[0]):
                news[a] += len(mails)
                news_last[a] = max(m["date"][:10] for m in mails)
            continue
        mine = [r for r in rows if r["mine"] and a in (r["to_addrs"] + "," + r["cc_addrs"])]
        allm = sorted(mails + mine, key=lambda r: r["date"])
        if not allm:
            continue
        dom = a.rsplit("@", 1)[-1]
        kind = ("government" if re.search(r"\.(gov|mil|us)$", dom) else "school" if dom.endswith(".edu") else
                "personal email" if dom in ("gmail.com", "yahoo.com", "hotmail.com", "outlook.com", "aol.com", "icloud.com", "pm.me", "protonmail.com") else
                "organization")
        subj = []
        for r in reversed(allm):
            s = short(r["subject"])
            if s and s not in subj:
                subj.append(s)
            if len(subj) == 6:
                break
        nm = names.get(a, "")
        lines = [f"# {nm or a}", "",
                 f"- Email: {a} ({kind}: {dom})",
                 f"- Contact with {name}: {allm[0]['date'][:10]} to {allm[-1]['date'][:10]}, {len(allm)} emails "
                 f"({len(mails)} from them, {len(mine)} from {name})",
                 f"- {name} replied/wrote: {'yes' if mine else 'no'}"]
        if any(m["kept"] == 1 for m in mails):
            lines.append("- In the career library: yes (some mail kept as notes)")
        lines += ["", "Recent subjects:"] + [f"- {s}" for s in subj]
        (out / "contacts" / f"{slug(nm or a.split('@')[0])}-{slug(dom, 30)}.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
        contacts += 1

    # threads: group by Gmail thread id, else by normalized subject + participants
    th = collections.defaultdict(list)
    for r in rows:
        key = r["thread"] or f"{r['src']}:{norm_subj(r['subject'])}"
        th[key].append(r)
    threads = 0
    written = set()
    for key, ms in th.items():
        ms.sort(key=lambda r: r["date"])
        if not (len(ms) >= 2 or any(m["mine"] for m in ms)) or all(bulk(m) for m in ms):
            continue
        who = []
        for m in ms:
            w = "me" if m["mine"] else (m["from_name"].strip('" ') or m["from_addr"])
            if w not in who:
                who.append(w)
        lines = [f"# {short(norm_subj(ms[0]['subject']) or '(no subject)', 90)}", "",
                 f"- {ms[0]['date'][:10]} to {ms[-1]['date'][:10]}, {len(ms)} emails; people: {', '.join(who[:6])}"
                 .replace("me", name, 1),
                 f"- {name} wrote {sum(m['mine'] for m in ms)} of them; last word: {'' + name if ms[-1]['mine'] else who[-1] if who else '?'}"]
        lab = {l for m in ms for l in re.findall(r'"?\\?(\w[\w /&-]{1,30})"?', m.get("labels") or "") if not l.startswith("Important")}
        lab -= {"Inbox", "Sent", "Starred", "Unread", "Opened"}
        if lab:
            lines.append(f"- Labels: {', '.join(sorted(lab)[:5])}")
        lines.append("")
        for m in ms[-8:]:
            lines.append(f"- {m['date'][:10]} {('' + name) if m['mine'] else short(m['from_name'] or m['from_addr'], 30)}: {short(m['subject'], 70)}")
        tp = out / "threads" / f"{ms[0]['date'][:10]}-{slug(norm_subj(ms[0]['subject']), 50)}.md"
        k = 2
        while tp.name in written:
            tp = tp.with_name(f"{tp.stem.rsplit('~', 1)[0]}~{k}.md")
            k += 1
        written.add(tp.name)
        tp.write_text("\n".join(lines) + "\n", encoding="utf-8")
        threads += 1

    # months
    by = collections.defaultdict(list)
    for r in rows:
        by[r["date"][:7]].append(r)
    for mon, ms in by.items():
        pers = [m for m in ms if not bulk(m) and not m["mine"]]
        top = collections.Counter(short(m["from_name"] or m["from_addr"], 40) for m in pers).most_common(6)
        sent = sorted((m for m in ms if m["mine"]), key=lambda r: r["date"])
        lines = [f"# {name}'s email, {mon}", "",
                 f"- {len(ms)} emails: {len(sent)} sent by {name}, {len(pers)} personal received, "
                 f"{len(ms) - len(sent) - len(pers)} bulk/automatic"]
        if top:
            lines.append("- Most from: " + "; ".join(f"{w} ({n})" for w, n in top))
        if sent:
            lines += ["", f"{name} wrote about:"] + [f"- {m['date'][:10]} {short(m['subject'], 70)}" for m in sent[:12]]
            if len(sent) > 12:
                lines.append(f"- … and {len(sent) - 12} more")
        (out / "months" / f"{mon}.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    nl = ["# Newsletters and automatic senders", "", f"{len(news)} senders, one line each (count, last email).", ""]
    nl += [f"- {names.get(a, a)} <{a}>: {n}, last {news_last[a]}" for a, n in news.most_common()]
    (out / "newsletters.md").write_text("\n".join(nl) + "\n", encoding="utf-8")
    idx = [f"# {name}'s email index (headers only)", "",
           f"- Built from {len(rows)} email headers ({min(r['date'] for r in rows)[:10]} to {max(r['date'] for r in rows)[:10]}).",
           f"- contacts/: {contacts} people and organizations", f"- threads/: {threads} real conversations",
           f"- months/: {len(by)} monthly timelines", f"- newsletters.md: {len(news)} bulk senders", "",
           "No email bodies or attachments are in these files; the career notes hold the details."]
    (out / "index.md").write_text("\n".join(idx) + "\n", encoding="utf-8")
    return {"contacts": contacts, "threads": threads, "months": len(by), "newsletters": len(news)}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", action="append", required=True)
    ap.add_argument("--owner", action="append", required=True)
    ap.add_argument("--name", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    print(build(load(a.db), a.owner, a.name, a.out))
