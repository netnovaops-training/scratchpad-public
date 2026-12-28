// core.js: shared by the side panel and the background worker. Talks only to your own Print Dammit.
const APP = "https://msdee.example.com", H = {"X-Requested-With": "printdammit"};
const nap = ms => new Promise(r => setTimeout(r, ms)), same = s => String(s || "").toLowerCase().replace(/[^a-z0-9]/g, "");
async function api(path, body) {
  const r = await fetch(APP + path, body ? {method: "POST", headers: {...H, "Content-Type": "application/json"}, body: JSON.stringify(body), credentials: "include"} : {headers: H, credentials: "include"}).catch(() => null);
  if (!r) throw new Error("Print Dammit didn't answer. Check your internet and try again.");
  if (r.status === 401 || r.status === 403 || r.redirected) throw new Error("This computer isn't linked to Print Dammit. Open your Print Dammit link here once, then try again.");
  const j = await r.json().catch(() => ({})); if (!r.ok) throw Object.assign(new Error(j.error || "That did not work. Try again."), {data: j}); return j;
}
async function file(id, k) { const r = await fetch(`${APP}/api/jobs/${id}/${k}.pdf?save=1`, {credentials: "include"}); if (!r.ok) throw new Error("The papers aren't ready yet. Try again in a minute.");
  const b = new Uint8Array(await r.arrayBuffer()); let s = ""; for (let i = 0; i < b.length; i += 32768) s += String.fromCharCode(...b.subarray(i, i + 32768));
  return {name: (r.headers.get("Content-Disposition") || "").match(/filename="([^"]+)"/)?.[1] || k + ".pdf", data: btoa(s)}; }
/** Both papers for one finished job, kept for a day so the panel and the next upload box can use them. */
async function packOf(j, profile) {
  const [resume, cover] = await Promise.all([file(j.id, "resume"), file(j.id, "cover")]);
  const p = {at: Date.now(), id: j.id, title: j.title, company: j.company, match: j.match, missing: j.missing, hours: j.hours, benefits: j.benefits, about: j.about, profile, resume, cover};
  await chrome.storage.local.set({pack: p}); return p;
}
/** Turn the upload menu on for the sites the person added. Chrome forgets these when the extension is updated, so the list is kept. */
async function syncSites() {
  const {sites = []} = await chrome.storage.local.get("sites"), ok = []; for (const s of sites) if (await chrome.permissions.contains({origins: [s]})) ok.push(s);
  const old = await chrome.scripting.getRegisteredContentScripts(); if (old.length) await chrome.scripting.unregisterContentScripts({ids: old.map(x => x.id)});
  if (ok.length) await chrome.scripting.registerContentScripts([{id: "hook", matches: ok, js: ["hook.js"], allFrames: true, runAt: "document_start", world: "MAIN"}, {id: "upload", matches: ok, js: ["page.js", "upload.js"], allFrames: true, runAt: "document_start"}]);
}
async function addSite(s) { const {sites = []} = await chrome.storage.local.get("sites"); await chrome.storage.local.set({sites: [...new Set([...sites, s])]}); await syncSites(); }
