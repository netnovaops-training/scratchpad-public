// panel.js: your buttons. The posting goes only to your own Print Dammit; your papers come back from there. Nothing here presses Submit.
const APP = "https://msdee.example.com", $ = i => document.getElementById(i), H = {"X-Requested-With": "printdammit"};
const say = (t, list) => { $("say").textContent = t; $("list").hidden = !list?.length; $("list").replaceChildren(...(list || []).map(x => { const l = document.createElement("li"); l.textContent = x; return l; })); };
const nap = ms => new Promise(r => setTimeout(r, ms)), same = s => String(s || "").toLowerCase().replace(/[^a-z0-9]/g, "");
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
async function api(path, body) {
  const r = await fetch(APP + path, body ? {method: "POST", headers: {...H, "Content-Type": "application/json"}, body: JSON.stringify(body), credentials: "include"} : {headers: H, credentials: "include"}).catch(() => null);
  if (!r) throw new Error("Print Dammit didn't answer. Check your internet and try again.");
  if (r.status === 401 || r.status === 403 || r.redirected) throw new Error("This computer isn't linked to Print Dammit. Open your Print Dammit link here once, then try again.");
  const j = await r.json().catch(() => ({})); if (!r.ok) throw new Error(j.error || "That did not work. Try again."); return j;
}
async function file(id, k) { const r = await fetch(`${APP}/api/jobs/${id}/${k}.pdf?save=1`, {credentials: "include"}); if (!r.ok) throw new Error("The papers aren't ready yet. Try again in a minute.");
  const b = new Uint8Array(await r.arrayBuffer()); let s = ""; for (let i = 0; i < b.length; i += 32768) s += String.fromCharCode(...b.subarray(i, i + 32768));
  return {name: (r.headers.get("Content-Disposition") || "").match(/filename="([^"]+)"/)?.[1] || k + ".pdf", data: btoa(s)}; }
function show(p) { pack = p; $("ready").hidden = false; $("job").textContent = `${p.title}, ${p.company}`; $("fit").textContent = `Fit: ${p.match}%`; $("miss").textContent = p.missing ? "Not proven yet: " + p.missing : ""; $("extra").textContent = [p.hours && "Hours: " + p.hours, p.benefits && "Benefits: " + p.benefits].filter(Boolean).join(". "); }
async function take(j, profile) { const [resume, cover] = await Promise.all([file(j.id, "resume"), file(j.id, "cover")]); const p = {at: Date.now(), id: j.id, title: j.title, company: j.company, match: j.match, missing: j.missing, hours: j.hours, benefits: j.benefits, profile, resume, cover}; await chrome.storage.local.set({pack: p}); show(p); }
const button = (id, f) => { $(id).onclick = async () => { $(id).disabled = true; try { await f(); } catch (e) { say(e.message); } $(id).disabled = false; }; };
button("make", async () => {
  $("ready").hidden = true; say("Reading the job…");
  const j = (await onPage("readJob"))[0];
  if (!j || j.text.length < 300) throw new Error("I can't see a job description here. Open the job so the full description shows. You can also highlight the description first.");
  if (!j.title || !j.company) throw new Error(`I read the description but not the ${j.title ? "company" : "job title"}. Highlight the whole posting, or add it on your Print Dammit page.`);
  const had = await api("/api/jobs"), old = had.jobs.find(x => !x.general && same(x.title) === same(j.title) && same(x.company) === same(j.company));
  if (old) { await take(old, had.profile); return say("You already have papers for this job. Here they are."); }
  await api("/api/jobs/ask", j); const t0 = Date.now(), ids = new Set(had.jobs.map(x => x.id));
  while (Date.now() - t0 < 240000) {
    say(`Making your résumé and letter… ${Math.round((Date.now() - t0) / 1000)} seconds`); await nap(1500);
    const d = await api("/api/jobs"), n = d.jobs.find(x => !ids.has(x.id));
    if (n) { await take(n, d.profile); return say("Ready. Read both before you send them."); }
  }
  throw new Error("This is taking too long. The papers will show up on your Print Dammit page.");
});
for (const k of ["resume", "cover"]) button(k, async () => {
  const r = await onPage("putFile", {kind: k, file: pack[k]}, true), hit = r.find(x => x.ok), what = k === "resume" ? "résumé" : "cover letter";
  say(hit ? `Your ${what} is in the ${hit.where}. Check that its name shows on the page.` : r.some(x => x.many) ? `This page has more than one upload box and none says ${what}. Press Save both, then pick the file yourself.` : `No upload box is open. Go to the step that asks for your ${what}, then press this again.`);
});
button("fill", async () => { const rs = await onPage("fillForm", pack, true), done = rs.flatMap(r => r.done), left = [...new Set(rs.flatMap(r => r.left))];
  say(done.length ? `Filled in ${done.length}. Check every green box.${left.length ? " These are yours to answer:" : ""} You press Submit.` : "I found no empty boxes I can fill here.", left); });
button("see", async () => { for (const k of ["cover", "resume"]) await chrome.tabs.create({url: `${APP}/api/jobs/${pack.id}/${k}.pdf`}); });
button("save", async () => { for (const k of ["cover", "resume"]) { const a = document.createElement("a"); a.href = "data:application/pdf;base64," + pack[k].data; a.download = pack[k].name; a.click(); await nap(600); } say("Saved in Downloads."); });
chrome.storage.local.get("pack").then(({pack: p}) => { if (p && Date.now() - p.at < 86400000) { show(p); say("These are your last papers. For a new job, press the top button."); } else chrome.storage.local.remove("pack"); });
