// panel.js: your buttons. The posting goes only to your own Print Dammit; your papers come back from there. Nothing here presses Submit.
const $ = i => document.getElementById(i);   // APP, api, file, same, nap, packOf, addSite: core.js
const say = (t, list) => { $("say").textContent = t; $("list").hidden = !list?.length; $("list").replaceChildren(...(list || []).map(x => { const l = document.createElement("li"); l.textContent = x; return l; })); };
let pack = null;
async function onPage(name, arg, allFrames) {
  const [t] = await chrome.tabs.query({active: true, lastFocusedWindow: true}), go = async () => {
    const target = {tabId: t.id, allFrames: !!allFrames};
    await chrome.scripting.executeScript({target, files: ["page.js"]});
    return (await chrome.scripting.executeScript({target, func: (n, a) => ({readJob, fillForm, putFile})[n](a), args: [name, arg ?? null]})).map(r => r.result).filter(Boolean); };
  try { return await go(); } catch (e) {
    if (!/^https:/.test(t?.url || "https:") ) throw new Error("This page can't be read. Open the job on its website.");
    throw new Error("Click the Job helper icon at the top of Chrome once on this page, then press the button again.");
  }
}
function show(p) { pack = p; $("ready").hidden = false; $("job").textContent = `${p.title}, ${p.company}`; $("fit").textContent = `Fit: ${p.match}%`; $("miss").textContent = p.missing ? "Not proven yet: " + p.missing : ""; $("extra").textContent = [p.hours && "Hours: " + p.hours, p.benefits && "Benefits: " + p.benefits].filter(Boolean).join(". "); $("about").textContent = p.about ? `What workers say: ${p.about.line}.` + (p.about.watch.length ? ` Watch for: ${p.about.watch.map(w => w.what.toLowerCase()).join("; ")}. Ask: ${p.about.watch.slice(0, 3).map(w => w.ask).join(" ")}` : "") + " These are other people's opinions, found by company name. Make sure it is the same company." : ""; }
async function take(j, profile) { show(await packOf(j, profile)); }
const button = (id, f) => { $(id).onclick = async () => { $(id).disabled = true; try { await f(); } catch (e) { say(e.message); } $(id).disabled = false; }; };
const form = $("form"), KEYS = ["link", "title", "company", "text"], vals = () => Object.fromEntries(KEYS.map(k => [k, form.elements[k].value.trim()]));
const put = j => { for (const k of KEYS) if (j[k] != null) form.elements[k].value = j[k]; };
let auto = "";   // what the page filled in. Anything you typed or changed yourself is never overwritten by the main button.
/** The open job -> the boxes, so you see what was understood. */
async function readPage() {
  const j = (await onPage("readJob"))[0];
  if (!j || j.text.length < 300) throw new Error("I can't see a job description here. Open the job so the full description shows, or paste it in the box.");
  put(j); auto = JSON.stringify(vals()); return j;
}
button("read", async () => { const j = await readPage(); $("ready").hidden = true; say(j.title && j.company ? "I read this job. Check the boxes, then press Make my résumé and letter." : `Fill in the ${j.title ? "company" : "job title"}, then press Make my résumé and letter.`); });
form.addEventListener("submit", async e => {
  e.preventDefault(); $("make").disabled = true; try { await make(); } catch (x) { if (x.data?.need) put(x.data); say(x.message); } $("make").disabled = false;
});
async function make() {
  $("ready").hidden = true; let j = vals();
  if (!KEYS.some(k => j[k]) || JSON.stringify(j) === auto) { say("Reading the job…"); await readPage(); j = vals(); }   // empty, or still the last page's words: read the page that is open now
  if (!j.link && j.text.length < 80) throw new Error("Paste the job description, or the link to the job.");
  if (j.text.length >= 80 && (!j.title || !j.company)) throw new Error(`Fill in the ${j.title ? "company" : "job title"}, then press the button again.`);
  const had = await api("/api/jobs"), old = j.title && j.company && had.jobs.find(x => !x.general && same(x.title) === same(j.title) && same(x.company) === same(j.company));
  if (old) { await take(old, had.profile); return say("You already have papers for this job. Here they are."); }
  say("Sending the job to Print Dammit…"); const sent = await api("/api/jobs/ask", j); if (sent.title) { put(sent); auto = JSON.stringify(vals()); }
  const t0 = Date.now(), ids = new Set(had.jobs.map(x => x.id));
  while (Date.now() - t0 < 240000) {
    say(`Making your résumé and letter… ${Math.round((Date.now() - t0) / 1000)} seconds`); await nap(1500);
    const d = await api("/api/jobs"), n = d.jobs.find(x => !ids.has(x.id));
    if (n) { await take(n, d.profile); say("Ready. Read both before you send them."); for (let i = 0; i < 8 && !pack.about; i++) { await nap(2500); const f = (await api("/api/jobs")).jobs.find(x => x.id === n.id); if (f?.about) { pack.about = f.about; await chrome.storage.local.set({pack}); show(pack); } } return; }
  }
  throw new Error("This is taking too long. The papers will show up on your Print Dammit page.");
}
for (const k of ["resume", "cover"]) button(k, async () => {
  const r = await onPage("putFile", {kind: k, file: pack[k]}, true), hit = r.find(x => x.ok), what = k === "resume" ? "résumé" : "cover letter";
  say(hit ? `Your ${what} is in the ${hit.where}. Check that its name shows on the page.` : r.some(x => x.many) ? `This page has more than one upload box and none says ${what}. Press Download both, then pick the file yourself.` : `No upload box is open. Go to the step that asks for your ${what}, then press this again.`);
});
let agreed = "";   // the exact list the person saw; anything different asks again
button("fill", async () => {
  const slim = {profile: pack.profile}, look = await onPage("fillForm", {...slim, go: false}, false), plan = look.flatMap(r => r.plan), key = JSON.stringify([look[0]?.origin, plan]);
  if (!plan.length) { $("fill").textContent = "Fill in my name and contact boxes"; return say("I found no empty boxes I can fill here."); }
  if (agreed !== key) { agreed = key; $("fill").textContent = "Yes, fill these in"; return say(`On ${look[0].site} I will fill in:`, plan); }
  const rs = await onPage("fillForm", {...slim, go: true, origin: look[0].origin, approved: plan}, false), left = [...new Set(rs.flatMap(r => r.left))]; agreed = ""; $("fill").textContent = "Fill in my name and contact boxes";
  if (rs.some(r => r.changed)) return say("The page changed, so I filled in nothing. Press the button again to see the new list.");
  say(`Filled in ${rs.flatMap(r => r.done).length}. Check every green box.${left.length ? " These are yours to answer:" : ""} You press Submit.`, left);
});
button("site", async () => {   // the upload menu on a site that is not in the built-in list; Chrome itself asks the person
  const [t] = await chrome.tabs.query({active: true, lastFocusedWindow: true});
  if (!/^https:/.test(t?.url || "")) throw new Error("Click the Job helper icon at the top of Chrome once on this page, then press the button again.");
  const site = new URL(t.url).origin + "/*"; if (!await chrome.permissions.request({origins: [site]})) return say("Nothing changed.");
  await addSite(site); say("Done. Refresh the page. When you press upload there, the menu opens.");
});
button("see", async () => { for (const k of ["cover", "resume"]) await chrome.tabs.create({url: `${APP}/api/jobs/${pack.id}/${k}.pdf`}); });
button("save", async () => { for (const k of ["cover", "resume"]) { const a = document.createElement("a"); a.href = "data:application/pdf;base64," + pack[k].data; a.download = pack[k].name; a.click(); await nap(600); } say("Both are in Downloads."); });
chrome.storage.local.get("pack").then(({pack: p}) => { if (p && Date.now() - p.at < 86400000) { show(p); say("These are your last papers. For a new job, open it and press Make my résumé and letter."); } else chrome.storage.local.remove("pack"); });
