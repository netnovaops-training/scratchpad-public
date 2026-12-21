"""patch_pdf_refile.py - ticket PDFs carry the trophy + Resolved note, and Paperless gets fresh copies (2026-12-08).
Jason asked "have the PDFs been going through paperless": yes, all closed tickets, but as copies made before the
Resolved notes and trophies existed. Run on the NUC.
1. closed_pdf: markdown() adds "Results trophy" (average tier + each badge, how it was scored, the judge's reason) and
   "Resolved" (fixed / not fixed / affected tickets) under "What changed"; fingerprint(t) = hash of the PDF version +
   ticket file + Resolved note, so a change to either makes a new PDF.
2. beta_preview: the PDF cache key is closed_pdf.fingerprint (was the ticket file only: a new Resolved note kept the
   old PDF).
3. closed_to_paperless: the state keeps the fingerprint per ticket; a changed ticket is re-filed: the old Paperless
   copy (same title) goes to Paperless' trash, the new PDF is uploaded. Old string entries count as changed, so the
   first run refreshes every closed ticket once."""
import pathlib

H = pathlib.Path.home()
L = H / "learning-src"


def patch(p, pairs):
    """Replace each old string (exactly once) and write."""
    s = p.read_text()
    for old, new in pairs:
        assert s.count(old) == 1, (p.name, old[:70])
        s = s.replace(old, new)
    p.write_text(s)
    print("patched", p.name)


patch(L / "closed_pdf.py", [
    ('import base64\n', 'import base64\nimport hashlib\n'),
    ('PER_RUN, MAX_FAIL = 5, 3\n',
     '''PER_RUN, MAX_FAIL = 5, 3
# 12-08: bump when the PDF layout changes, so cached PDFs and Paperless copies are rebuilt (fingerprint below)
PDF_VERSION = "2026-12-08 trophy+resolved"
TIERS = ((90, "Gold"), (80, "Silver"), (70, "Bronze"), (50, "Pass"), (0, "Failing"))
RSTATE = {"good": "Good", "was-bad": "Was bad, fixed", "left": "Still wrong"}
RKIND = {"security": "security", "speed": "speed", "reliability": "reliability", "money": "money", "data": "data",
         "ux": "ease of use"}


def _resolved(t):
    """The Resolved note {fixed, not_fixed, links} of ticket t (ticket_resolved cache), {} when none."""
    try:
        import ticket_resolved
        r = ticket_resolved.get(t["fields"].get("ID", ""), t) or {}
    except Exception:  # noqa: BLE001  no note must never stop a PDF
        return {}
    return {k: r.get(k) for k in ("fixed", "not_fixed", "links")}


def fingerprint(t):
    """12-char hash of what a ticket's PDF is made from: PDF_VERSION + ticket file + Resolved note."""
    return hashlib.sha256((PDF_VERSION + "\\0" + t["text"] + "\\0" + json.dumps(_resolved(t), sort_keys=True))
                          .encode()).hexdigest()[:12]


def trophy_md(t):
    """Markdown lines for "Results trophy" and "Resolved" (12-08); [] when the ticket has neither."""
    out = []
    res = tl.results(t)[:6]
    if res:
        sc = [r["score"] for r in res if r["score"] is not None]
        avg = round(sum(sc) / len(sc)) if sc else None
        tier = next((n for low, n in TIERS if avg is not None and avg >= low), None)
        out += ["", "::: {.card .done}", f"## Results trophy: {tier} {avg}" if tier else "## Results", "",
                (f"Average of {len(sc)} scored result{'s' if len(sc) > 1 else ''} out of 100. Gold 90-100 done and "
                 "proven, Silver 80-89 small gaps, Bronze 70-79 a real gap, Pass 50-69 partly done or unproven, "
                 "Failing under 50.") if tier else "No result is scored yet.", ""]
        for r in res:
            how = {"measured": "measured", "judged": "AI judged", "typed": "scored by hand"}.get(r["source"], "")
            score = (f"**{next(n for low, n in TIERS if r['score'] >= low)} {r['score']}** ({how}"
                     + (", AI drafted" if r.get("drafted") else "") + "). ") if r["score"] is not None else (
                "Not scored yet" + (" (AI drafted)" if r.get("drafted") else "") + ". ")
            out.append(f"- {score}{RSTATE.get(r['state'], r['state'])}: {RKIND.get(r['kind'], r['kind'])}. "
                       f"{one_line(r['text'], 300)}" + (f" _Judge: {one_line(r['why'], 200)}_" if r.get("why") else ""))
        out.append(":::")
    r = _resolved(t)
    if r.get("fixed"):
        out += ["", "::: {.card .plan}", "## Resolved", "", f"**Fixed:** {one_line(r['fixed'], 800)}", ""]
        if r.get("not_fixed"):
            out += [f"**Not fixed:** {one_line(r['not_fixed'], 800)}", ""]
        for x in (r.get("links") or [])[:5]:
            out.append(f"- Affects [#{x.get('id')}]({SITE}{x.get('id')}): {one_line(x.get('how', ''), 300)}")
        out.append(":::")
    return out
'''),
    ('''        out.append(f"**{one_line(c.get('_brief') or f.get('Issue', ''), 1500)}**")
    out.append(":::")''',
     '''        out.append(f"**{one_line(c.get('_brief') or f.get('Issue', ''), 1500)}**")
    out.append(":::")
    try:   # 12-08: trophy + Resolved note right under what changed
        out += trophy_md(tl.read(c["name"]))
    except Exception:  # noqa: BLE001  a ticket file that cannot be read must not stop the PDF
        pass'''),
])

patch(L / "beta_preview.py", [
    ('''    h = hashlib.sha256(t["text"].encode()).hexdigest()[:12]
    f = PDFDIR / f"{tid}-{h}.pdf"''',
     '''    import closed_pdf
    h = closed_pdf.fingerprint(t)   # 12-08: ticket file + Resolved note + PDF layout version (was the file only)
    f = PDFDIR / f"{tid}-{h}.pdf"'''),
])

patch(L / "closed_to_paperless.py", [
    ('''    done = json.loads(STATE.read_text()) if STATE.exists() else {}
    todo = [n for n in cp.closed_names() if n not in done]''',
     '''    done = json.loads(STATE.read_text()) if STATE.exists() else {}
    # 12-08: state value = {"at", "fp"}; a ticket whose PDF fingerprint changed (or an old string entry) is re-filed
    fps = {}
    for n in cp.closed_names():
        try:
            fps[n] = cp.fingerprint(cp.tl.read(n))
        except Exception:  # noqa: BLE001  unreadable ticket: leave it for the next run
            pass
    todo = [n for n in fps if not isinstance(done.get(n), dict) or done[n].get("fp") != fps[n]]'''),
    ('''            if pl.exists(tok, title):
                done[name] = "already there"
                continue
            if dry:
                print("would file:", title)
                continue
            pl.upload(tok, title, cp.pdf_for(c), tag_ids, ext=".pdf")
            done[name] = dt.datetime.now().isoformat(timespec="minutes")
            sent += 1
            log(f"filed: {title}")''',
     '''            if dry:
                print("would file:", title, "(replaces the old copy)" if name in done else "")
                continue
            pdf = cp.pdf_for(c)   # build first: a Pi failure must not leave the ticket with no copy at all
            old = pl.api(tok, "/api/documents/?page_size=10&fields=id&title__iexact=" + pl.urllib.parse.quote(title))
            for d in old.get("results", []):
                pl.api(tok, f"/api/documents/{int(d['id'])}/", method="DELETE")   # Paperless trash, restorable
            pl.upload(tok, title, pdf, tag_ids, ext=".pdf")
            done[name] = {"at": dt.datetime.now().isoformat(timespec="minutes"), "fp": fps[name]}
            sent += 1
            log(f"filed: {title}" + (f" (replaced {len(old.get('results', []))} old)" if old.get("results") else ""))'''),
])
