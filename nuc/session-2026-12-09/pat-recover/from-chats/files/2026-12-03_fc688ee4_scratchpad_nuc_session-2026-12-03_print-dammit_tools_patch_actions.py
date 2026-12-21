"""patch_actions.py (2026-12-03): add "what do you want?" actions to Print Dammit (skills.py, app.py, index.html).
Jason: "just what I want / more detailed / make it bigger / break it down / all the contacts and important information /
what do I really need to do / top 5 / one page quick glance / write this resume to fit the job posting"."""
from pathlib import Path

D = Path(__file__).resolve().parent.parent


def patch(name, pairs):
    p = D / name
    s = p.read_text(encoding="utf-8")
    for a, b in pairs:
        assert s.count(a) == 1, (name, a[:70])
        s = s.replace(a, b)
    p.write_text(s, encoding="utf-8", newline="\n")


patch("skills.py", [
    ('KINDS = ("job", "receipt", "flyer", "va", "other")\n',
     '''KINDS = ("job", "receipt", "flyer", "va", "other")

# What she wants from the page (Jason 12-03). Added to the skill guidance; "big" and "glance" also change the layout.
ACTIONS = {
    "nicer": ("Make it nicer", ""),
    "short": ("Just what I need", "Only the essentials: at most 5 facts, at most 2 very short sections, no extras."),
    "detail": ("More detailed", "Be thorough: keep every detail, up to 10 facts and 8 sections; explain each part "
                                "of the document fully in plain words."),
    "big": ("Make it bigger", "Keep it short enough to read in large print: at most 6 facts and 4 short sections."),
    "breakdown": ("Break it down for me", "Explain it in plain everyday words, like to a friend. Sections are "
                                          "numbered steps or parts (headings like '1. What this is'); no jargon; "
                                          "say what each part means for her."),
    "contacts": ("All the contacts and key info", "facts = every name, phone number, email, address, website, "
                                                  "account/claim/case number and date in the document. table = "
                                                  "columns [Who, Phone, Email, Address] with one row per person or "
                                                  "office. Sections only for anything else important."),
    "todo": ("What do I really need to do?", "Focus only on what she must do: todo = every action with its "
                                            "deadline, soonest first; callout = the most urgent one; facts = the "
                                            "dates, places and numbers those actions need; at most 2 sections."),
    "top5": ("Top 5", "sections = exactly 5, headings '1.' to '5.', the five most important points, most "
                      "important first, 1-3 sentences each. At most 5 facts."),
    "glance": ("One-page quick glance", "A one-page quick glance: callout = one-sentence summary; up to 8 facts; "
                                        "up to 4 sections of 1-2 sentences; todo list. It must fit on one page."),
    "tailor": ("Fit my resume to a job", "The document has her RESUME and a JOB POSTING. Write her resume again so "
                                         "it fits the job: title = her name; subtitle = the job title she is "
                                         "applying for; facts = her contact details; sections = Summary (2-3 "
                                         "sentences aimed at this job), Experience (her jobs, matching skills "
                                         "first), Skills (those the posting asks for that she really has), "
                                         "Education. Use ONLY experience, skills, dates and schools that are in "
                                         "her resume; reword and reorder, never add anything she has not done. "
                                         "todo = posting requirements her resume does not show, so she can decide."),
}
'''),
    ('def ask(kind, text=None, image=None, mime="image/jpeg"):',
     'def ask(kind, text=None, image=None, mime="image/jpeg", action="nicer"):'),
    ('    guide = SKILLS.get(kind) or ("Decide which fits best: " + " | ".join(f"{k}: {v}" for k, v in SKILLS.items()))\n',
     '    guide = SKILLS.get(kind) or ("Decide which fits best: " + " | ".join(f"{k}: {v}" for k, v in SKILLS.items()))\n'
     '    if ACTIONS.get(action, ("", ""))[1]:\n'
     '        guide += "\\nWHAT SHE ASKED FOR (this wins over the guidance above): " + ACTIONS[action][1]\n'),
    ('def render(d, from_photo=False):', 'def render(d, from_photo=False, action="nicer"):'),
    ('    flyer = d["kind"] == "flyer"\n',
     '    flyer = d["kind"] == "flyer"\n    big, glance = action == "big", action == "glance"\n'),
    (".foot{{font-size:8.5pt;",
     "{'body{{font-size:17pt}} h1{{font-size:28pt}} .facts td,.facts th,.todo li,.grid td{{font-size:16pt}} .box h2{{font-size:17pt}}' if big else ''}\n"
     "{'body{{font-size:10.5pt;line-height:1.3}} h1{{font-size:17pt;margin-top:8px}} .box{{margin:6px 18px}} .facts td,.facts th{{padding:4px 8px}}' if glance else ''}\n"
     ".foot{{font-size:8.5pt;"),
])

patch("app.py", [
    ('            page, used = skill_page(job[2], **job[1])\n            if page is None:\n                raise RuntimeError(used)\n            extra["skill"] = used\n            pdf = gotenberg("/forms/chromium/convert/html", [("index.html", page)], LETTER)\n',
     '            page, used = skill_page(job[2], action=job[3], **job[1])\n            if page is None:\n                raise RuntimeError(used)\n            extra["skill"] = used\n            pdf = gotenberg("/forms/chromium/convert/html", [("index.html", page)], LETTER)\n'
     '            if job[3] == "glance" and (pdf_pages(pdf) or 1) > 1:   # quick glance must be ONE page: shrink\n'
     '                pdf = gotenberg("/forms/chromium/convert/html", [("index.html", page)], {**LETTER, "scale": "0.8"})\n'),
    ('def skill_page(kind, text=None, image=None, mime="image/jpeg"):',
     'def skill_page(kind, text=None, image=None, mime="image/jpeg", action="nicer"):'),
    ('        d = skills.clean(skills.ask(kind, text=text, image=image, mime=mime), text or "", kind)',
     '        d = skills.clean(skills.ask(kind, text=text, image=image, mime=mime, action=action), text or "", kind)'),
    ('    note = f"{d[\'kind\']}" + (',
     '    note = f"{d[\'kind\']}" + (f", {skills.ACTIONS[action][0].lower()}" if action != "nicer" else "") + ('),
    ('    return skills.render(d, from_photo=image is not None), note',
     '    return skills.render(d, from_photo=image is not None, action=action), note'),
    ('''        kind = str(req.get("kind") or "auto")
        kind = kind if kind in skills.KINDS else "auto"
        f = FILES / f"{it['id']}.{it['ext']}"''',
     '''        kind = str(req.get("kind") or "auto")
        kind = kind if kind in skills.KINDS else "auto"
        action = str(req.get("action") or "nicer")
        action = action if action in skills.ACTIONS else "nicer"
        f = FILES / f"{it['id']}.{it['ext']}"
        if action == "tailor":   # resume (this item) + job posting (another item), both must have readable words
            post = next((x for x in load() if x["id"] == str(req.get("with", ""))), None)
            if not post or post["id"] == it["id"]:
                return self.send(400, {"error": "Pick the job posting too."})
            resume = skills.doc_text(f, it["ext"])
            posting = skills.doc_text(FILES / f"{post['id']}.{post['ext']}", post["ext"])
            if len(resume) < 20 or len(posting) < 20:
                return self.send(422, {"error": "I can't read the words in one of them. Add them as PDF, Word or "
                                                "pasted text."})
            new = new_item(email, ("Resume for: " + post["name"])[:80], "pdf", "application/pdf", 0,
                           status="converting")
            add(new, ("nicer", {"text": f"RESUME:\\n{resume}\\n\\nJOB POSTING:\\n{posting}"}, "job", "tailor"))
            return self.send(200, new)'''),
    ('''        new = new_item(email, ("Nicer: " + it["name"])[:80], "pdf", "application/pdf", 0, status="converting")
        add(new, ("nicer", src, kind))''',
     '''        label = skills.ACTIONS[action][0]
        new = new_item(email, f"{label}: {it['name']}"[:80], "pdf", "application/pdf", 0, status="converting")
        add(new, ("nicer", src, kind, action))'''),
])

patch("static/index.html", [
    ('''        <button class="link nicer">&#10024; Make it nicer</button>''',
     '''        <select class="action" aria-label="What do you want?">
          <option value="nicer">Make it nicer</option><option value="short">Just what I need</option>
          <option value="detail">More detailed</option><option value="big">Make it bigger</option>
          <option value="breakdown">Break it down for me</option><option value="contacts">All the contacts and key info</option>
          <option value="todo">What do I really need to do?</option><option value="top5">Top 5</option>
          <option value="glance">One-page quick glance</option><option value="tailor">Fit my resume to a job</option></select>
        <select class="with" aria-label="Which job posting?" hidden></select>
        <button class="go nicer">&#10024; Make it</button>'''),
    ('''    const r = await fetch('/api/nicer', {method:'POST', headers:{...H,'Content-Type':'application/json'},
      body: JSON.stringify({id, kind: card.querySelector('.kind').value})});''',
     '''    const action = card.querySelector('.action').value, w = card.querySelector('.with');
    if (action === 'tailor' && !w.value) { toast('Pick the job posting first.'); return; }
    const r = await fetch('/api/nicer', {method:'POST', headers:{...H,'Content-Type':'application/json'},
      body: JSON.stringify({id, kind: card.querySelector('.kind').value, action, with: w.value})});'''),
    ("$('#queue').onclick = async e => {",
     """// "Fit my resume to a job": show a second picker listing the other items (the job posting).
$('#queue').onchange = e => {
  if (!e.target.classList.contains('action')) return;
  const card = e.target.closest('.item'), w = card.querySelector('.with');
  w.hidden = e.target.value !== 'tailor';
  if (!w.hidden) w.innerHTML = '<option value="">Which one is the job posting?</option>' +
    [...document.querySelectorAll('.item')].filter(c => c !== card)
      .map(c => '<option value="' + c.dataset.id + '">' + esc(c.querySelector('h3').firstChild.textContent) + '</option>').join('');
};
$('#queue').onclick = async e => {"""),
])
print("patched")
