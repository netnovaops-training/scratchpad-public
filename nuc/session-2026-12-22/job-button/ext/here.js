// here.js (only on your own Print Dammit page): answers "is Job helper installed and working?" so the page can hide its own form. It says the version and yes or no, nothing else.
addEventListener("message", async e => {
  if (e.source !== window || e.origin !== location.origin || e.data?.pdHelper !== "ask" || !chrome.runtime?.id) return;
  const r = await chrome.runtime.sendMessage({do: "here"}).catch(() => null); if (r?.ok) postMessage({pdHelper: "answer", version: r.ok.version, working: r.ok.working}, location.origin);
});
