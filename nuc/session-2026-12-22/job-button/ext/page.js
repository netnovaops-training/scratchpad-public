// page.js: the functions that run inside the tab you are on. On the job sites in manifest.json it also reads the posting you have open, and keeps it only in this browser until you press a button.
// readJob: the posting on this page -> {title, company, text, link}. fillForm: puts your details in EMPTY boxes. Never presses a button.
function readJob() {
  const plain = h => { const d = new DOMParser().parseFromString(String(h || "").replace(/<(br|\/p|\/li|\/h\d|\/div)[^>]*>/gi, "$&\n"), "text/html"); return d.body.textContent.replace(/[ \t]+/g, " ").replace(/\n\s*\n+/g, "\n").trim(); };
  const q = (...s) => { for (const x of s) { const e = document.querySelector(x); if (e?.innerText?.trim()) return e.innerText.trim(); } return ""; };
  let out = {title: "", company: "", text: ""};
  for (const s of document.querySelectorAll('script[type="application/ld+json"]')) { try { const j = JSON.parse(s.textContent), a = Array.isArray(j) ? j : j["@graph"] || [j];
    const p = a.find(x => x?.["@type"] === "JobPosting"); if (p) { out = {title: plain(p.title), company: plain(p.hiringOrganization?.name || p.hiringOrganization), text: plain(plain(p.description).includes("<") ? plain(p.description) : p.description)}; break; } } catch {} }
  const sel = String(getSelection()).trim();
  let sure = out.text.length >= 300;   // the site itself marked this as a job
  const known = q("#jobDescriptionText", ".jobs-description__content", ".jobs-description", ".show-more-less-html__markup", "[data-automation-id=jobPostingDescription]", "#content .job__description", "[itemprop=description]", ".posting-page .content"), body = sel.length > 300 ? sel : known || q("article", "main"); sure ||= known.length >= 300 || sel.length > 300;
  if (sel.length > 300 || out.text.length < 300) out.text = body || document.body.innerText;
  out.title ||= q("[data-testid=jobsearch-JobInfoHeader-title]", ".job-details-jobs-unified-top-card__job-title", ".top-card-layout__title", "[data-automation-id=jobPostingHeader]", "[itemprop=title]", ".posting-headline h2", "h1");
  out.company ||= q("[data-testid=inlineHeader-companyName]", "[data-company-name]", ".job-details-jobs-unified-top-card__company-name", ".topcard__org-name-link", "[itemprop=hiringOrganization]", ".company-name") || document.querySelector('meta[property="og:site_name"]')?.content || "";
  const tidy = (s, n) => s.replace(/\s*- job post$/i, "").replace(/\s+/g, " ").trim().slice(0, n);
  const u = new URL(location.href), jk = u.searchParams.get("jk") || u.searchParams.get("vjk");
  const link = /(^|\.)indeed\.com$/.test(u.hostname) && jk ? `https://www.indeed.com/viewjob?jk=${encodeURIComponent(jk)}` : u.origin + u.pathname + (/linkedin|greenhouse|lever/.test(u.hostname) ? "" : u.search);
  return {title: tidy(out.title, 100), company: tidy(out.company, 60), text: out.text.trim().slice(0, 12000), link: link.slice(0, 400), sure};
}
function fillForm(pack) {
  const p = pack.profile, done = [], left = [], plan = [], jobs = [], sx = scrollX, sy = scrollY;   // pack.go false = only say what would be filled
  const SKIP = /ssn|social security|birth|\bdob\b|\bage\b|gender|\bsex\b|race|ethnic|hispanic|veteran|disab|religio|orientation|pronoun|criminal|convict|salary|pay rate|password|captcha|reference|emergency|supervisor|manager|employer|referr/i;
  const RULES = [[/first.?name|given.?name|^fname/i, p.first], [/last.?name|family.?name|surname|^lname/i, p.last], [/e-?mail/i, p.email], [/phone|mobile|cell|^tel/i, p.phone], [/linked.?in/i, p.linkedin],
    [/web.?site|portfolio|personal (site|url)/i, p.website], [/^(city|town)\b|\bcity\b|address-level2/i, p.city], [/^state\b|\bstate\b|province|address-level1/i, p.state], [/full.?name|^name\b|your name|legal name/i, p.name]];
  const seen = e => {   // only a box the person can really see: not transparent, tiny, off the page, clipped away or covered (12-22 review)
    if (e.checkVisibility && !e.checkVisibility({checkOpacity: true, checkVisibilityCSS: true, opacityProperty: true, visibilityProperty: true})) return false;
    e.scrollIntoView({block: "center", inline: "nearest", behavior: "instant"});
    const b = e.getBoundingClientRect(), x = b.left + b.width / 2, y = b.top + b.height / 2;
    if (b.width < 20 || b.height < 10 || x < 0 || y < 0 || x > innerWidth || y > innerHeight) return false;
    for (let n = e; n; n = n.parentElement) if (+getComputedStyle(n).opacity < .3) return false;
    const top = e.getRootNode().elementFromPoint(x, y); return !!top && (top === e || e.contains(top) || [...(e.labels || [])].some(l => l.contains(top)));
  };
  const label = e => [e.labels?.[0]?.innerText, e.getAttribute("aria-label"), (e.getAttribute("aria-labelledby") || "").split(" ").map(i => document.getElementById(i)?.innerText || "").join(" "), e.placeholder].filter(Boolean).join(" ").replace(/\s+/g, " ").trim();
  const near = e => { let n = e; for (let i = 0; i < 4 && n; i++, n = n.parentElement) { const t = n.innerText?.trim(); if (t && t.length < 200) return t; } return ""; };
  const mark = e => { e.style.outline = "3px solid #2f7d4f"; e.style.outlineOffset = "2px"; };
  const set = (e, v) => { Object.getOwnPropertyDescriptor(Object.getPrototypeOf(e), "value").set.call(e, v); for (const t of ["input", "change", "blur"]) e.dispatchEvent(new Event(t, {bubbles: true})); mark(e); };
  const roots = [document]; for (const x of document.querySelectorAll("*")) if (x.shadowRoot) roots.push(x.shadowRoot);
  const all = s => roots.flatMap(r => [...r.querySelectorAll(s)]);
  for (const e of all("input, textarea, select")) {
    const type = (e.type || "").toLowerCase();
    if (["hidden", "password", "submit", "button", "checkbox", "radio", "file", "image", "reset", "search"].includes(type) || e.disabled || e.readOnly || !seen(e)) continue;
    const l = label(e), key = [l, e.name, e.id, e.autocomplete].join(" | ");
    if (SKIP.test(l || key)) { left.push(l || e.name); continue; }
    if (e.value && e.tagName !== "SELECT") continue;
    const hit = RULES.find(([rx, v]) => v && [l, e.name, e.id, e.autocomplete].some(s => s && rx.test(s)));
    if (hit && e.tagName === "SELECT") { const o = [...e.options].find(o => [o.value, o.text].some(t => t.trim().toLowerCase() === hit[1].toLowerCase() || (hit[1] === "NV" && t.trim() === "Nevada"))); if (o && !e.value) { plan.push(`${(l || e.name).slice(0, 40)}: ${o.text.trim()}`); jobs.push([e, o.value, l || e.name]); } else if (!e.value) left.push(l || e.name); }
    else if (hit && e.tagName !== "TEXTAREA") { plan.push(`${(l || e.name).slice(0, 40)}: ${hit[1]}`); jobs.push([e, hit[1], l || e.name]); }
    else if (l) left.push(l);
  }
  scrollTo(sx, sy);
  if (pack.go) {   // look first, compare with exactly what the person approved, and only then type (12-22 review: the page could change in between)
    if (location.origin !== pack.origin || JSON.stringify(plan) !== JSON.stringify(pack.approved)) return {done, plan, changed: true, site: location.hostname, origin: location.origin, left: []};
    for (const [e, v, n] of jobs) if (e.isConnected) { set(e, v); done.push(n); }
  }
  return {done, plan, site: location.hostname, origin: location.origin, left: [...new Set(left.filter(Boolean).map(s => s.slice(0, 60)))].slice(0, 12)};
}
function takesPdf(e) { return !e.disabled && !e.webkitdirectory && !(e.accept && !/pdf|\*\/\*|application\/\*/i.test(e.accept)); }
function boxKind(box) {   // "resume", "cover" or "" from the words on and around an upload box
  const CV = /resume|résumé|\bcv\b/i, CL = /cover/i, own = e => [e.labels?.[0]?.innerText, e.getAttribute("aria-label"), e.name, e.id].filter(Boolean).join(" ");
  const words = e => { let t = own(e), n = e.parentElement; for (let i = 0; i < 5 && n && !CV.test(t) && !CL.test(t); i++, n = n.parentElement) { if (n.querySelectorAll("input[type=file]").length > 1) break; const x = n.innerText?.trim(); if (x && x.length < 400) t += " " + x; } return t; };
  const is = e => { const t = words(e), a = own(e); return CL.test(a) ? "cover" : CV.test(a) ? "resume" : CV.test(t) ? "resume" : CL.test(t) ? "cover" : ""; };
  return is(box);
}
function putFile({kind, file}) {   // one file into the matching upload box. Hidden boxes count: most sites hide the real one behind a button.
  const roots = [document]; for (const x of document.querySelectorAll("*")) if (x.shadowRoot) roots.push(x.shadowRoot);
  const boxes = roots.flatMap(r => [...r.querySelectorAll("input[type=file]")]).filter(takesPdf); if (!boxes.length) return null;
  const named = boxes.filter(e => boxKind(e) === kind), open = boxes.filter(e => !boxKind(e)), e = named[0] || (kind === "resume" && open.length === 1 ? open[0] : null);
  if (!e) return {ok: false, many: open.length > 1};
  const dt = new DataTransfer(); dt.items.add(new File([Uint8Array.from(atob(file.data), c => c.charCodeAt(0))], file.name, {type: "application/pdf"}));
  e.files = dt.files; for (const n of ["input", "change"]) e.dispatchEvent(new Event(n, {bubbles: true}));
  return {ok: true, where: named[0] ? (kind === "resume" ? "résumé box" : "cover letter box") : "upload box"};
}
if (typeof module !== "undefined") module.exports = {readJob, fillForm, putFile, boxKind, takesPdf};
