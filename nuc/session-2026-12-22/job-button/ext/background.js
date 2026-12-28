// background.js: opens the panel, and does the asking for the upload menu (upload.js). The page never sees your job list or details, only the paper you pick.
importScripts("core.js");
chrome.action.onClicked.addListener(t => chrome.sidePanel.open({windowId: t.windowId}));
chrome.runtime.onInstalled.addListener(d => { syncSites(); if (d.reason === "install" || (d.reason === "update" && d.previousVersion !== chrome.runtime.getManifest().version)) chrome.tabs.create({url: "hello.html"}); }); chrome.runtime.onStartup.addListener(syncSites);
const S = chrome.storage.session, get = async k => (await S.get(k))[k], good = j => j && j.title && j.company && String(j.text || "").length >= 300;
const match = (jobs, j) => jobs.find(x => !x.general && same(x.title) === same(j.title) && same(x.company) === same(j.company));
const brief = p => ({id: p.id, title: p.title, company: p.company, match: p.match, missing: p.missing || "", about: p.about?.line || "", watch: (p.about?.watch || []).slice(0, 2).map(w => w.what)});
const DO = {
  /** My jobs asks: is the helper here, and can it really reach Print Dammit as you? */
  async here() { return {version: chrome.runtime.getManifest().version, working: await api("/api/jobs").then(() => true, () => false)}; },
  /** A job posting is open. Kept in this browser's memory only; sent nowhere. */
  async seen({job}, tab) { if (good(job) && job.sure) await S.set({["job" + tab]: job, last: {job, at: Date.now()}}); },
  /** Which job is this upload for? This page, the page around it, or the job looked at just before. The menu shows the name, so the person can tell. */
  async job({job}, tab, frame) {
    let j = good(job) && job.sure ? job : null, earlier = false;
    if (!j && frame) { const t = await chrome.tabs.sendMessage(tab, {do: "read"}, {frameId: 0}).catch(() => null); if (good(t) && t.sure) j = t; }
    if (!j) { const l = await get("last"); j = await get("job" + tab) || (l && Date.now() - l.at < 3600000 ? l.job : null); earlier = !!j; }
    if (!j && good(job)) j = job;
    await S.remove("use" + tab); if (!j) return {none: true};
    await S.set({["use" + tab]: {job: j}}); const d = await api("/api/jobs");
    return {title: j.title, company: j.company, earlier, have: !!match(d.jobs, j)};
  },
  async start(_, tab) {
    const u = await get("use" + tab); if (!u) throw new Error("Close this and press upload again.");
    const d = await api("/api/jobs"), old = match(d.jobs, u.job);
    if (old) { const p = await packOf(old, d.profile); await S.set({["use" + tab]: {...u, id: p.id}}); return brief(p); }
    await S.set({["use" + tab]: {...u, id: "", before: d.jobs.map(x => x.id)}}); await api("/api/jobs/ask", u.job); return {wait: true};
  },
  async poll(_, tab) {
    const u = await get("use" + tab), d = await api("/api/jobs"), n = u?.before && d.jobs.find(x => !u.before.includes(x.id) && same(x.company) === same(u.job.company)); if (!n) return {wait: true};
    const p = await packOf(n, d.profile); await S.set({["use" + tab]: {job: u.job, id: p.id}}); return brief(p);
  },
  async file({kind}, tab) { const u = await get("use" + tab), {pack} = await chrome.storage.local.get("pack"); if (!u?.id || !["resume", "cover"].includes(kind)) throw new Error("Close this and press upload again."); return pack?.id === u.id ? pack[kind] : file(u.id, kind); },
  /** Both PDFs into Downloads, with the names an employer sees. */
  async save(_, tab) { for (const kind of ["cover", "resume"]) { const f = await DO.file({kind}, tab); await chrome.downloads.download({url: "data:application/pdf;base64," + f.data, filename: f.name.replace(/[^\w.-]/g, "-"), saveAs: false}); } },
  async read({kind}, tab) { const u = await get("use" + tab); if (u?.id && ["resume", "cover"].includes(kind)) await chrome.tabs.create({url: `${APP}/api/jobs/${u.id}/${kind}.pdf`}); }
};
chrome.runtime.onMessage.addListener((m, from, reply) => {
  if (from.id !== chrome.runtime.id || !from.tab || !Object.hasOwn(DO, m?.do)) return;
  DO[m.do](m, from.tab.id, from.frameId).then(r => reply({ok: r ?? {}}), e => reply({error: e.message})); return true;
});
