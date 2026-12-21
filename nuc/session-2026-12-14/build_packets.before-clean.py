"""Build the three VA helpless-child packets (Vanesa Samos, DAV, Jason) under Documents\\VA-Packets.

Sources: Jason's uploaded packets (VA-Packets-work\\in-*), the NAS evidence copy (VA-Claim-Evidence).
Each packet gets a "00 Contents" PDF (rendered by Playwright Chromium) and a zip. Re-runnable:
each packet folder is rebuilt from scratch. Outcome 2026-12-14: see README.md. Checklist and rebuttal now come from va-packets-fix (Rebel removed at Jason's request, 12-14).
"""
import html, shutil, zipfile
from pathlib import Path
from playwright.sync_api import sync_playwright

DOCS = Path(r"C:\Users\USER\Documents")
WORK, EV, OUT = DOCS / "VA-Packets-work", DOCS / "VA-Claim-Evidence", DOCS / "VA-Packets"
UP = Path(r"C:\Users\USER\.claude\uploads\4e3e1869-9e6d-50b2-a451-9471118cc405")
VAN = WORK / "in-vanesa"

RENAME = {  # source names that mislead; checked by reading the pages 12-14
    "PDF_Drive backup_docs_health_ellis mental heatlh report feb 2 2011-merged.pdf":
        "Ellis Mental Health 11-16-2020 assessment and 01-12-2021 psychiatrist intake.pdf",
}
NEW_RECORDS = [  # found on the NAS 12-14, not in the R1-R9 packet
    ("ECM&M 7-31-2007.pdf", "Emerald Coast Mood & Memory progress note, 07/31/2007"),
    ("ECM&M 9-26-2007.pdf", "Emerald Coast Mood & Memory progress note, 09/26/2007"),
    ("PDF_Drive backup_docs_health_ellis mental heatlh report feb 2 2011-merged.pdf",
     "Ellis Outpatient Mental Health, Hometown: pages 1-4 psychiatrist intake 01/12/2021 (Dr. Sturman); "
     "pages 5-17 assessment 11/16/2020 (D. Dzembo, LCSW-R). Printed 02/11/2021, not a 2011 visit"),
    ("2015-01-13 jason Owner voc rehab records 01.13.14.pdf",
     "Vocational Rehabilitation file (full copy, includes the Napier evaluation R7)"),
    ("dr igleburger Mental Illness Evaluation 1-22-2015(1).pdf",
     "Dr. Igleburger, Mental Illness Evaluation 01/22/2015 (compare with R8)"),
    ("2015-02-16 dr igleburger AHCHORS CLINIC Mental Illness Evaluation 1-22-2015.pdf",
     "Same evaluation, Anchor Clinic copy"),
    ("child support docs.pdf", "Okaloosa court case 1999-DR-1970: child-support filings with attached records"),
]
DAV_EXTRA = [  # evidence items E11, E13-E18 and email finds already on the NAS
    ("high school diploma-page-001.pdf", "Fort Walton Beach High School diploma, 2003 (E11 until the transcript arrives)"),
    ("2021-01-21 official transcript from Jason Owner.pdf", "NW Florida State College official transcript"),
    ("2021-08-23 Student Loan Permanent Discharge.pdf", "Dept. of Education TPD discharge application"),
    ("2026-11-09 benefit-verification-letter.pdf", "SSA benefit verification letter, 11/2026"),
    ("social-security-statement.pdf", "SSA statement with earnings record (E18)"),
    ("2025-01-17 2024W2 a3efb4e5-6ba5-4c70-a29d-ca26754ecf9b.pdf", "2024 W-2 (E15, find the Domino's employer name)"),
    ("PDF_Documents_paystubs since nov.pdf", "Pay stubs since Nov 2023"),
    ("W-2 Wage and Tax Statement for work study.pdf", "Work-study W-2"),
    ("w2 2015 001.jpg", "2015 W-2 (photo)"),
]
CLAIM = [
    (Path("D:/scratchpad/nuc/session-2026-12-14/va-packets-fix") / "DAV Checklist.pdf", "DAV Checklist.pdf", "DAV action checklist and evidence list"),
    (Path("D:/scratchpad/nuc/session-2026-12-14/va-packets-fix") / "DAV Checklist.docx", "DAV Checklist.docx", "Same, editable"),
    (Path("D:/scratchpad/nuc/session-2026-12-14/va-packets-fix") / "Rebuttal Package.pdf", "Rebuttal Package.pdf", "Filing plan, 21-4138 draft, clinician template, timeline"),
    (Path("D:/scratchpad/nuc/session-2026-12-14/va-packets-fix") / "Rebuttal Package.docx", "Rebuttal Package.docx", "Same, editable"),
    (Path("D:/scratchpad/nuc/session-2026-12-14/va-packets-fix") / "Private notes for DAV.pdf", "Private notes for DAV.pdf", "Jason's medical and school notes, kept off the website"),
]


def contents_pdf(folder, title, intro, sections):
    rows = "".join(
        f"<h2>{html.escape(h)}</h2><table>" + "".join(
            f"<tr><td>{html.escape(a)}</td><td>{html.escape(b)}</td></tr>" for a, b in items) + "</table>"
        for h, items in sections)
    page = f"""<html><head><meta charset="utf-8"><style>
body{{font:11pt system-ui,Segoe UI,sans-serif;margin:40px;color:#1d2430}} h1{{font-size:20pt;margin:0 0 4px}}
.sub{{color:#5b6576;margin-bottom:18px}} h2{{font-size:12.5pt;margin:20px 0 6px;color:#1f4e8c}}
table{{border-collapse:collapse;width:100%}} td{{border-bottom:1px solid #e3e7ee;padding:5px 6px;vertical-align:top}}
td:first-child{{width:48%;font-weight:600}}</style></head><body><h1>{html.escape(title)}</h1>
<div class="sub">{html.escape(intro)}</div>{rows}</body></html>"""
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page()
        pg.set_content(page)
        pg.pdf(path=str(folder / "00 Contents.pdf"), format="Letter", margin={"top": "0.5in", "bottom": "0.5in"})
        b.close()


def put(src, dest_dir, name=None):
    dest_dir.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dest_dir / (name or Path(src).name))


def copy_tree(src, dest):
    shutil.copytree(src, dest, dirs_exist_ok=True)


def zip_dir(folder):
    z = OUT / f"{folder.name}.zip"
    with zipfile.ZipFile(z, "w", zipfile.ZIP_DEFLATED) as zf:
        for f in sorted(folder.rglob("*")):
            if f.is_file():
                zf.write(f, f.relative_to(folder))


OUT.mkdir(exist_ok=True)
for name in ("1 Vanesa Samos - clinician packet", "2 DAV - claim packet", "3 Jason - full copy"):
    shutil.rmtree(OUT / name, ignore_errors=True)  # rebuilt from the sources above every run

# 1 Vanesa
v = OUT / "1 Vanesa Samos - clinician packet"
copy_tree(VAN, v)
r_files = sorted(p.name for p in (VAN / "2 Separate files").iterdir())
contents_pdf(v, "Clinician packet - Site Owner",
             "For Vanesa Samos, PMHNP, Luminous Psychiatric. Please complete and sign the Clinician's Statement "
             "(folder 3, or pages 63-66 of the full packet).",
             [("1 Full packet", [("Clinician Statement Request - Site Owner.pdf", "Everything in one PDF (67 pages)")]),
              ("2 Separate files", [(n, "") for n in r_files]),
              ("3 Clinician Statement - Word", [("Clinicians Statement - Site Owner.docx", "Editable statement")])])

# 2 DAV
d = OUT / "2 DAV - claim packet"
for src, name, _ in CLAIM:
    put(src, d / "1 Checklist and rebuttal", name)
put(VAN / "1 Full packet" / "Clinician Statement Request - Site Owner.pdf", d / "2 Clinician packet (R1-R9)")
for f, _ in NEW_RECORDS:
    put(EV / f, d / "3 New records found 12-14-2026", RENAME.get(f))
for f, _ in DAV_EXTRA:
    put(EV / f, d / "4 School, SSA and work records")
put(UP / "b1386448-about_blank.pdf", d / "6 For DAV to decide", "Okaloosa court record 2005 CF 002201.pdf")
put(WORK / "gmail" / "Ellis letter 2021-07.pdf", d / "6 For DAV to decide", "Ellis treatment letter 07-15-2021.pdf")
contents_pdf(d, "DAV claim packet - Davetta C. Simmons, helpless child: Site Owner",
             "Supplemental Claim (VA Form 20-0995). Deadline to protect the effective date: 08/13/2027. "
             "Evidence target: 02/19/2027. Signed lay statements and the Clinician's Statement follow as they return.",
             [("1 Checklist and rebuttal", [(n, w) for _, n, w in CLAIM]),
              ("2 Clinician packet (R1-R9)", [("Clinician Statement Request - Site Owner.pdf",
                                               "Full 67-page packet sent to Vanesa Samos; statement pages 63-66")]),
              ("3 New records found 12-14-2026", [(RENAME.get(f, f), w) for f, w in NEW_RECORDS]),
              ("4 School, SSA and work records", DAV_EXTRA),
              ("5 Found on Google Drive (in the Drive copy only)", [
                  ("Owner Court File.pdf", "Court file, case 1999-DR-1970 (saved 10/2020)"),
                  ("Personal Health Record Page.pdf", "Page sent to attorney Angela West, 10/2020"),
                  ("Ellis behavioral health 11-16-2020 part 2.pdf", "Ellis 11/16/2020 assessment, other pages (pairs with folder 3)"),
                  ("Davetta DD214.pdf", "Veteran's discharge record"),
                  ("Davetta VA Disability letter.pdf", "Veteran's VA disability letter"),
                  ("Davetta VA letter of disability determination.pdf", "Veteran's VA rating determination"),
                  ("Davetta VA CERT.pdf", "VA benefits certificate"),
                  ("VA Dependency Hearing - FINAL Prep (Jason notes)", "Jason's hearing notes with Zanetta's (08/2026)")]),
              ("6 For DAV to decide", [("Okaloosa court record 2005 CF 002201.pdf",
                  "Arrest 09/2005 at age 20, misdemeanor battery, probation. Shows indigency findings in 2005 and 2007. "
                  "DAV to decide whether it helps or hurts before submitting"),
                  ("Ellis treatment letter 07-15-2021.pdf",
                   "From Gmail. Ellis social worker to a court: in care with Dr. Sturman every 3 months, therapy "
                   "every 2 weeks, groups weekly. Shows treatment still going in 2021; also mentions sobriety "
                   "goals and a court, so DAV decides")]),
              ("Note", [("Award Letter 07-28-2005.pdf on file", "Same SSA ALJ decision as R3; the letter itself is dated 07/28/2006")])])

# 3 Jason
j = OUT / "3 Jason - full copy"
copy_tree(v, j / "1 Vanesa packet")
copy_tree(d, j / "2 DAV packet")
copy_tree(EV, j / "3 All NAS evidence (index.csv)")
contents_pdf(j, "Jason's copy - VA helpless-child claim",
             "Both packets exactly as sent, plus every NAS document that matched the search (see index.csv).",
             [("Folders", [("1 Vanesa packet", "Clinician packet as sent (new records went to DAV only)"),
                           ("2 DAV packet", "Checklist, rebuttal, clinician packet, new records, school/SSA/work"),
                           ("3 All NAS evidence (index.csv)", "142 files found 12-14-2026; maybe.csv = weak matches")])])

for name in ("1 Vanesa Samos - clinician packet", "2 DAV - claim packet", "3 Jason - full copy"):
    zip_dir(OUT / name)
    n = sum(1 for f in (OUT / name).rglob("*") if f.is_file())
    print(name, n, "files", round((OUT / f"{name}.zip").stat().st_size / 1e6, 1), "MB zip")
