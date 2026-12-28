"""prep_attsales.py (12-22): one-page prep for Jason's second interview, Dec 23. Every "you" line is a library or history record. Sends one mail to Jason only."""
import subprocess, sys
from email.message import EmailMessage
from pathlib import Path
H = Path.home(); sys.path.insert(0, str(H / "career-kb-tools")); sys.path.insert(0, str(H / "learning-src"))
B = """<h1>Second interview: AT&amp;T sales</h1>
<p><b>Wednesday, December 23, 9:30 AM.</b> Las Vegas Premier Marketing, 1455 E Tropicana Ave, Suite 730, Las Vegas 89119. The email's signature says Suite 720, so try both. Phone (725) 600-5934. In person with an account manager, 20 to 30 minutes, professional clothes. Get there at 9:15.</p>
<p><b>Bring:</b> two printed resumes, a pen and your ID. Read this page first and leave it in the car.</p>
<h2>Tell me about yourself (30 seconds)</h2>
<p>"I started in a small computer shop, building and selling computers face to face. At Burger King I earned a promotion to Team Leader and was the top achiever for three years. Then I ran walk-up tech support for a campus of more than 5,000 people. I like finding out what someone needs and explaining it in plain words. That's why AT&amp;T sales makes sense to me."</p>
<h2>True stories to use</h2>
<ul><li><b>Selling:</b> At Tech Advanced Computers you built and sold full systems, parts and upgrades in person (May 2005 to June 2007).</li>
<li><b>Recommending the right thing:</b> At Burger King you settled complaints and suggested items based on what each customer wanted.</li>
<li><b>Working under pressure:</b> At SUNY Hometown your three-person team handled over 1,000 requests a year and beat its service target by 15%.</li>
<li><b>Making tech simple:</b> You built same-day guest Wi-Fi with QR codes, and the front desk stopped having to call IT.</li></ul>
<h2>Questions they may ask</h2>
<ul><li><b>Sell me this pen.</b> Ask first: "What do you use now, and what bugs you about it?" Then match one feature to that answer, and ask for the sale.</li>
<li><b>How do you handle a no?</b> "I thank them, ask one question to learn why, and move to the next person. I don't take it home."</li>
<li><b>Why sales, with your tech background?</b> "People buy when they understand it. Explaining tech is what I do best."</li></ul>
<h2>Ask them before you say yes</h2>
<ul><li>Is there a base hourly wage, or is it commission only? Your floor is $18 an hour.</li><li>Am I a W-2 employee or an independent contractor?</li><li>Is it in a store, at events, or door to door?</li><li>What did a new person really take home in the first month?</li><li>Is training paid? What days and hours?</li><li>Can a sale be taken back out of my pay later?</li><li>Do I pay for anything, like gas, a uniform or a background check?</li><li>Can I have the offer and pay plan in writing, and a day to read it?</li></ul>
<p><b>Why these matter:</b> some reviews on Indeed and Glassdoor say this company's sales job is commission only, with long days, and that pay came up late in the process. Others praise the team and training. Reviews are only opinions, so ask and get it in writing. Don't pay for anything or sign the same day if you're unsure.</p>
<h2>After</h2><p>Send a short thank-you to hr@lasvegaspremiermarketing.com the same day.</p>"""
CSS = "@page{size:Letter;margin:.5in .65in}body{font:10.6pt/1.33 Carlito,Calibri,sans-serif;color:#000;margin:0}h1{font-size:20pt;line-height:1.1;margin:0 0 4px}h2{font-size:12pt;margin:8px 0 2px;border-bottom:1.5px solid #000}p{margin:3px 0;text-wrap:pretty}ul{margin:2px 0;padding-left:17px}li{margin:1.5px 0;text-wrap:pretty}"
import packs as P, re
pdf = P.pdf(f"<!doctype html><html lang=en><meta charset=utf-8><title>Interview prep</title><style>{CSS}</style><body>{B}</body></html>"); n = len(re.findall(rb"/Type\s*/Page[^s]", pdf)); (H / "career-packs/jason/_interview/att-prep.pdf").write_bytes(pdf); print("pages", n)
if "send" in sys.argv and n == 1:
    import weekly_email as W
    m = EmailMessage(); m["From"] = f"Career helper <{W.GMAIL}>"; m["To"] = W.GMAIL; m["Subject"] = "Tomorrow 9:30 AM: AT&T second interview prep"
    m.set_content("Wednesday, December 23, 9:30 AM. Las Vegas Premier Marketing, 1455 E Tropicana Ave, Suite 730 (signature says 720). (725) 600-5934. The prep sheet and your sales resume are attached."); m.add_alternative(f"<div style='font:16px/1.5 Arial,sans-serif;max-width:640px'>{B}</div>", subtype="html")
    for a, b in (("Interview-Prep-ATT-Sales.pdf", pdf), ("Site Owner-Resume-Sales.pdf", (H / "career-packs/jason/_masters/sales/resume.pdf").read_bytes())): m.add_attachment(b, maintype="application", subtype="pdf", filename=a)
    W.smtp_send(m); print("sent")
