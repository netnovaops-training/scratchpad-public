#!/usr/bin/env python3
"""help_docs_patch.py - 2026-11-28 (T1093 follow-up): file Jason's Novashare uploads onto the public help pages.

Jason: "the en are SSA and the other PDFs are for tuson ... ocr the numbers and emails and information to be quick
read take out any other languages not English".
Inputs: ~/oneoff/helpdocs/clean/ (English-only SSA PDFs; Spanish page 2 already cut from EN-05-10081/10098/10503 with
qpdf, found by a per-page Spanish word count) and ~/oneoff/helpdocs/ocr/ (ocrmypdf text layer on the two
screenshot PDFs). Numbers below were read from pdftotext/OCR output, not typed from memory.
Skipped on purpose: "Services City of Tucson.pdf" (general city services list: alarms, business licences; not help).
Old Veterans Crisis Line 555-0100 on the 2025 TPCH flyer is NOT copied: it is now 988, press 1.
"""
import shutil
from pathlib import Path

H = Path.home()
HELP = H / "nuc-homelab/web/public/help"
CLEAN, OCR = H / "oneoff/helpdocs/clean", H / "oneoff/helpdocs/ocr"
SSA_PUBS = "https://www.ssa.gov/pubs/"

# ---------- Tucson ----------
tf = HELP / "tucson/files"
for src, dst in [
    (CLEAN / "TPCH-Coordinated-Entry-Access-Points-4.23.2025.pdf", "tpch-coordinated-entry-access-points-2025.pdf"),
    (OCR / "tpch_net_coordinated_entr___.pdf", "tpch-access-points-page-nov-2026.pdf"),
    (OCR / "www_tucsonaz_gov_Departme___.pdf", "city-of-tucson-housing-first.pdf"),
    (CLEAN / "Emergency Shelter in Tucson, AZ _ Gospel Rescue Mission.pdf", "gospel-rescue-mission-shelter.pdf"),
]:
    shutil.copyfile(src, tf / dst)
    (tf / dst).chmod(0o644)

TPCH = "https://tpch.net/coordinated-entry-for-homeless-services/"
HF = "https://www.tucsonaz.gov/Departments/Housing-and-Community-Development/Addressing-and-Ending-Homelessness/Housing-First"
p = HELP / "tucson/index.html"
s = p.read_text()

old_ce = f'<a href="{TPCH}">List of access points</a>\n'
assert s.count(old_ce) == 1
s = s.replace(old_ce, f'''<ul class="quick">
<li><b>Salvation Army</b>, by phone only, Mon to Sat 2 to 7 p.m.: <a href="tel:+15206225411">555-0101</a></li>
<li><b>Our Family Services</b>, by phone only, Mon to Fri 9 a.m. to 4 p.m.: <a href="tel:+15203231708">555-0102</a></li>
<li><b>Primavera HIP</b>, 702 S. 6th Ave. In person Mon, Wed, Thu, Fri 9 a.m. to 12:30 p.m. By phone Mon, Wed, Thu, Fri 1 to 4 p.m., Tue 8 a.m. to 4 p.m.: <a href="tel:+15206235111">555-0103</a></li>
<li><b>La Frontera RAPP Day Center</b>, 4554 S. Palo Verde Rd. In person only, Mon to Fri 8 a.m. to 4 p.m.</li>
<li><b>Interfaith Community Services</b>, 2820 W. Ina Rd: <a href="tel:+15202976049">555-0104 ext. 4999</a> or <a href="tel:+15204770989">555-0105</a></li>
</ul>
<p>If you leave a message, they call back within 1 business day. Check in with your assessor every 30 days to stay on the list.</p>
<a href="{TPCH}">Full list and map</a>
''')
s = s.replace('<span class="src">Source: <a href="https://tpch.net/coordinated-entry-for-homeless-services/">tpch.net</a></span></div>\n<div class="card"><b>Salvation Army Hospitality House</b>',
              '<span class="src">Source: <a href="https://tpch.net/coordinated-entry-for-homeless-services/">tpch.net</a> (page saved Nov 28, 2026)</span></div>\n'
              f'''<div class="card"><b>City of Tucson: find a shelter bed</b>
<p>Four city shelters for adults, couples and families. Call for a bed, or call 311 to reach street outreach (showers, supplies, a path to housing).</p>
<a class="call" href="tel:+15205596829">555-0106</a> &nbsp; <a class="call" href="tel:311">Call 311</a>
<p>Housing office: 310 N. Commerce Park Loop. <a href="tel:+15207914171">555-0107</a>, <a href="mailto:HCDAdmin@tucsonaz.gov">HCDAdmin@tucsonaz.gov</a></p>
<span class="src">Source: <a href="{HF}">City of Tucson Housing First</a> (page saved Nov 28, 2026)</span></div>
<div class="card"><b>Salvation Army Hospitality House</b>''', 1)

old_grm = '''<p>Christian outreach: shelter, meals and recovery programs for men, women and children.</p>
<a class="call" href="tel:+15207401501">555-0108</a>
<span class="src">Source: <a href="https://commonladder.org/tucson.html">Common Ladder Tucson list</a></span></div>'''
assert s.count(old_grm) == 1
s = s.replace(old_grm, '''<p>Shelter for men, women and families: a bed, showers, laundry, hot meals every day, clothes and case help. 4550 S. Palo Verde Rd.</p>
<p><b>Walk-in intake:</b> Mon to Fri, 6 a.m. to 2:30 p.m. Office: Mon to Fri, 8 a.m. to 4:30 p.m.</p>
<a class="call" href="tel:+15207401501">555-0108</a> &nbsp; <a href="mailto:info@grmtucson.com">info@grmtucson.com</a>
<span class="src">Source: <a href="https://grmtucson.com/emergency-shelter/">grmtucson.com</a> (page saved Nov 28, 2026)</span></div>''')

old_dl = '<h2>Someone to talk to</h2>\n'
assert s.count(old_dl) == 1
s = s.replace(old_dl, f'''<div class="card"><b>Coordinated Entry access points (TPCH flyer, April 2025)</b>
<p>The printed one-page list. Hours have changed since; the list above is newer.</p>
<a href="files/tpch-coordinated-entry-access-points-2025.pdf">Download PDF</a>
<span class="src">Source: <a href="https://tpch.net/wp-content/uploads/TPCH-Coordinated-Entry-Access-Points-4.23.2025.pdf">tpch.net</a></span></div>
<div class="card"><b>Coordinated Entry access points with map (saved Nov 2026)</b>
<p>A saved copy of the TPCH web page. Text is searchable.</p>
<a href="files/tpch-access-points-page-nov-2026.pdf">Download PDF</a>
<span class="src">Source: <a href="{TPCH}">tpch.net</a></span></div>
<div class="card"><b>City of Tucson Housing First programs (saved Nov 2026)</b>
<p>Outreach, mobile showers, city shelters and housing help, in one page.</p>
<a href="files/city-of-tucson-housing-first.pdf">Download PDF</a>
<span class="src">Source: <a href="{HF}">tucsonaz.gov</a></span></div>
<div class="card"><b>Gospel Rescue Mission emergency shelter (saved Nov 2026)</b>
<a href="files/gospel-rescue-mission-shelter.pdf">Download PDF</a>
<span class="src">Source: <a href="https://grmtucson.com/emergency-shelter/">grmtucson.com</a></span></div>

<h2>Someone to talk to</h2>
<div class="card"><b>Emerge! domestic violence hotline</b>
<p>Free, private help any time if someone at home is hurting or scaring you.</p>
<a class="call" href="tel:+15207954266">555-0109</a> &nbsp; <a class="call" href="tel:+18884280101">1-555-0110</a>
<span class="src">Source: <a href="https://tpch.net/wp-content/uploads/TPCH-Coordinated-Entry-Access-Points-4.23.2025.pdf">TPCH flyer</a>, <a href="https://www.emergecenter.org">emergecenter.org</a></span></div>
<div class="card"><b>Safe Place (youth ages 12 to 17)</b>
<a class="call" href="tel:+15203205122">555-0111</a>
<span class="src">Source: <a href="https://tpch.net/wp-content/uploads/TPCH-Coordinated-Entry-Access-Points-4.23.2025.pdf">TPCH flyer</a></span></div>
''')
if ".quick{" not in s:
    s = s.replace("</style>", ".quick{margin:10px 0 0;padding-left:20px;font-size:17px}.quick li{margin:6px 0}\n</style>", 1)
p.write_text(s)

# ---------- Las Vegas: Social Security ----------
vf = HELP / "las-vegas/files/ssa"
vf.mkdir(parents=True, exist_ok=True)
for f in sorted(CLEAN.glob("EN-*.pdf")):
    shutil.copyfile(f, vf / f.name.lower())
    (vf / f.name.lower()).chmod(0o644)

GROUPS = [
    ("Disability, payments and Medicare", [
        ("EN-05-10029", "Disability benefits", "Who qualifies and how to apply."),
        ("EN-05-10153", "When you get disability benefits", "What to report, and when."),
        ("EN-05-10031-2026", "Payment calendar 2026", "Your pay day for every month."),
        ("EN-05-10031-2027", "Payment calendar 2027", "Next year's pay days."),
        ("EN-05-10565", "Faster claims for veterans rated 100% disabled", "VA 100% P&amp;T rating? Ask for this."),
        ("EN-05-10017", "Military service and Social Security", "Extra credit for years in uniform."),
        ("EN-05-11106", "SSI in Nevada, 2026", "Extra monthly help for low income."),
        ("EN-05-10508", "Extra Help with Medicare drug costs", "Lower prescription costs."),
        ("EN-05-10101", "SNAP (food money) facts", "Food help for people on SSA or SSI."),
        ("EN-05-10003", "2026 update", "This year's amounts and limits."),
        ("EN-05-10045", "Windfall Elimination Provision ends", "Pension rule that cut some checks is gone."),
        ("EN-05-10098", "Overpayments", "If SSA says you were paid too much."),
        ("EN-05-10053", "Disability reviews", "How SSA checks you still qualify."),
        ("EN-05-10069", "How work affects your benefits", None),
        ("EN-05-10095", "Working while disabled", None),
    ]),
    ("Appeals and your rights", [
        ("EN-05-10058", "Your right to question a decision", "How to appeal."),
        ("EN-05-10075", "Your right to a representative", "Someone can help you deal with SSA."),
        ("EN-80-102", "How to attend your hearing", None),
        ("EN-05-10071", "Complaint about a hearing judge", None),
        ("EN-64-110", "Adult disability starter kit", "Checklist before you apply."),
    ]),
    ("Retirement, family and survivors", [
        ("EN-05-10070", "Your retirement benefit: how it's figured", None),
        ("EN-05-10147", "When to start retirement benefits", None),
        ("EN-05-10084", "Survivors benefits", None),
        ("EN-05-10036", "Parent's benefits", None),
        ("EN-05-10085", "Benefits for children", None),
        ("EN-05-10044", "5 things every woman should know", None),
        ("EN-05-10014", "What same-sex couples need to know", None),
        ("EN-05-10063", "Special payments after retirement", None),
        ("EN-05-10072", "How you earn credits", None),
        ("EN-05-10081", "Fix your earnings record", None),
    ]),
    ("Other topics", [
        ("EN-05-10062", "Ticket to Work", None),
        ("EN-05-10503", "Reporting wages on SSI", None),
        ("EN-05-10137", "Payments while outside the U.S.", None),
        ("EN-05-10093", "New number for domestic violence victims", None),
        ("EN-05-10009", "Numbers and cards for DACA", None),
        ("EN-05-10021", "Household workers", None),
        ("EN-05-10133", "What prisoners need to know", None),
        ("EN-05-10504", "Re-entering the community after incarceration", None),
        ("EN-05-10505", "Information for funeral homes", None),
        ("EN-05-10088", "Incentive payments for institutions", None),
    ]),
]
have = {f.name for f in vf.glob("*.pdf")}
listed = set()
cards = []
for title, items in GROUPS:
    lis = []
    for code, name, note in items:
        fn = code.lower() + ".pdf"
        assert fn in have, fn
        listed.add(fn)
        src = SSA_PUBS + code + ".pdf" if code.startswith("EN-05") else SSA_PUBS
        lis.append(f'<li><a href="files/ssa/{fn}">{name}</a>' + (f" {note}" if note else "")
                   + f' <span class="src-in">(<a href="{src}">ssa.gov</a>)</span></li>')
    cards.append(f'<div class="card"><b>{title}</b>\n<ul class="quick">\n' + "\n".join(lis) + "\n</ul></div>")
assert listed == have, have - listed

old_ssa = '''<div class="card"><b>Social Security</b>
<p>Questions about SSA or SSDI payments, a new card, or a change of address. Most things can also be done online.</p>
<a class="call" href="tel:+18007721213">1-555-0112</a> &nbsp; <a href="https://www.ssa.gov">ssa.gov</a>
<span class="src">Source: <a href="https://www.ssa.gov">ssa.gov</a></span></div>'''
p = HELP / "las-vegas/index.html"
s = p.read_text()
assert s.count(old_ssa) == 1
s = s.replace(old_ssa, '''<div class="card top"><b>Social Security: quick read</b>
<p>Payments, a new card, a change of address. Least busy: 8 to 10 a.m., later in the week, later in the month.</p>
<a class="call" href="tel:+18007721213">1-555-0112</a> &nbsp; <a href="https://www.ssa.gov/myaccount">ssa.gov/myaccount</a>
<p><b>Pay day</b> follows your birthday: 1st to 10th, second Wednesday. 11th to 20th, third Wednesday. 21st to 31st, fourth Wednesday. On Social Security before May 1997, or on both SSA and SSI? Social Security comes on the 3rd, SSI on the 1st. Late? Wait 3 mail days, then call.</p>
<ul class="quick">
<li>Deaf or hard of hearing (TTY): <a href="tel:+18003250778">1-555-0113</a></li>
<li>Medicare: <a href="tel:+18006334227">1-555-0114</a> (TTY <a href="tel:+18774862048">1-555-0115</a>)</li>
<li>Direct deposit help (U.S. Treasury): <a href="tel:+18003331795">1-555-0116</a></li>
<li>SNAP food help line: <a href="tel:+18002215689">1-555-0117</a></li>
<li>Ticket to Work help line: <a href="tel:+18669687842">1-555-0118</a></li>
<li>Unfair hearing complaint: <a href="mailto:Fair.ALJ.Hearings@SSA.gov">Fair.ALJ.Hearings@SSA.gov</a></li>
</ul>
<span class="src">Source: Social Security booklets below (payment calendar 2026, publication 05-10031, and others)</span></div>

<h2>Social Security booklets (English)</h2>
<p class="sub">Official free booklets, copied here so they open fast. Tap a title to read it.</p>
''' + "\n".join(cards))
if ".quick{" not in s:
    s = s.replace("</style>", ".quick{margin:10px 0 0;padding-left:20px;font-size:17px}.quick li{margin:6px 0}\n"
                  ".src-in,.src-in a{font-size:13px;font-weight:400;color:var(--ink2)}\n</style>", 1)
p.write_text(s)
print("tucson files:", sorted(x.name for x in tf.iterdir()))
print("ssa files:", len(have))
