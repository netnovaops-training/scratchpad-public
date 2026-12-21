"""Add Jason's 12/14/2026 evening facts to the DAV Checklist and Rebuttal Package (docx), in his words.

Reads the Rebel-free copies in this folder, writes them back in place. Rebuild PDFs afterwards with
Gotenberg on the NUC (see README). Facts come only from what Jason said on 12/14 (checklist.json items
P16, P19-P21, R17, R20-R21, R23-R25, D9); nothing new is added here.
"""
import copy
import docx

DIR = r"D:\scratchpad\nuc\session-2026-12-14\va-packets-fix"

DAV_ITEMS = [
    "30. Walmart #919, 748 Beal Pkwy NW, Fort Walton Beach, FL (2003, cart pusher, about 6 months; Jason missed 33 days and was fired): personnel file and the workers' comp injury report (cart injury). Walmart People Services 1-555-0122; Florida Division of Workers' Compensation, DWCPublicRecordsRequest@myfloridacfo.com.",
    "31. Fort Walton Beach Medical Center: add the emergency visit in the days after his high school graduation (05/24/2003), before his 18th birthday, and the MRI, EEG and EKG to item 7.",
    "32. Dr. James L. Igleburger: Emerald Coast Mood & Memory, 2005-2008 (he now owns IglePSYCH, Inc., 14 Racetrack Rd NW, Fort Walton Beach, FL 32547, 555-0123 per an online directory; ask for the ECMM records), and Anchor Clinic, 2010-2012. Dates are Jason's; compare items 5 and 6.",
    "33. White Wilson Medical Center, Fort Walton Beach area: full chart from age 17, including tests and the many treatments that did not help.",
    "34. Military dependent medical records: Eglin AFB, Hurlburt Field, and Davetta's base near Manila, Philippines (1985, before the volcano), including birth records. Jason says there was birth trauma and other early events.",
    "35. FEMA Disaster Recovery Assistance file, Hurricane Ivan (2004): 1-555-0124 or fema-foia@fema.dhs.gov. Jason was homeless after Ivan, at 19.",
    "36. Florida driving record (FLHSMV): the wreck and lost license after Hurricane Ivan.",
    "37. SSA Itemized Statement of Earnings (Form SSA-7050): every employer by year. Jason says about 40 jobs, all part time or temp, every one ended (quit, fired or let go).",
    "38. SSA overpayment notices from the Burger King job (Broadway, Menands, NY, 2017-2021, 15-18 hours a week): his earnings went over SSA's limit within 4 months and the overpayment was taken from his back pay.",
    "39. Okaloosa-Walton Community College (now Northwest Florida State College): enrollment at 17, right after high school; he went to one class, walked out and returned his books.",
    "40. Case 2005 CF 002201 probation file (Okaloosa): Jason's account is in the private notes for DAV.",
]

TIMELINE = [
    "2003: Walmart #919, Fort Walton Beach, cart pusher about 6 months; missed 33 days, fired; workers' comp cart injury.",
    "2003 (age 17): enrolled at Okaloosa-Walton Community College after graduation (05/24/2003); left after one class.",
    "2004: homeless after Hurricane Ivan (age 19); FEMA help, a car, a wreck and a lost license.",
    "Probation, 1 year (case 2005 CF 002201; dates from the case file), failed only for an unpaid fine; jailed on a failure-to-pay warrant the day his first SSA back pay was released; then homeless 3 months in Fort Walton Beach.",
    "2017-2021: Burger King, Broadway, Menands, NY, 15-18 hours a week, his longest job; earnings went over SSA's limit within 4 months and the overpayment came out of back pay.",
    "Overall: about 40 jobs, all part time or temp, every one ended. SSA checks are paid to Jason directly (no payee).",
    "Answered 12/14/2026: Jason says the 2022-2024 work was not a trial work period or Ticket to Work.",
]


def add_after(anchor, texts):
    """Insert copies of the anchor paragraph (same style and bullet) after it, one per text."""
    last = anchor
    for t in texts:
        new = copy.deepcopy(anchor._p)
        last._p.addnext(new)
        p = docx.text.paragraph.Paragraph(new, anchor._parent)
        for r in p.runs[1:]:
            r._r.getparent().remove(r._r)
        p.runs[0].text = ("\u2610 " if anchor.text.startswith("\u2610") else "") + t
        last = p


def main():
    d = docx.Document(DIR + r"\DAV Checklist.docx")
    anchor = next(p for p in d.paragraphs if p.text.startswith("\u2610 29."))
    add_after(anchor, DAV_ITEMS)
    d.save(DIR + r"\DAV Checklist.docx")

    r = docx.Document(DIR + r"\Rebuttal Package.docx")
    tw = next(p for p in r.paragraphs if "trial work period or Ticket to Work" in p.text)
    add_after(tw, TIMELINE)
    r.save(DIR + r"\Rebuttal Package.docx")
    print("ok")


if __name__ == "__main__":
    main()
