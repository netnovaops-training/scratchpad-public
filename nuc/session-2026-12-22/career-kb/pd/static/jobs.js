// 12-22 "My jobs" (P1-OPS-career-kb-5): packs made by the career helper. Tap to read, apply on the company's own page,
// then mark it. Nothing is ever sent to a company from here. Casey: 403 -> stays hidden. Same look as My appointments.
(() => {
  const box = document.getElementById("jobs");
  if (!box) return;
  const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}[c]));
  const list = box.querySelector(".jbl"), more = box.querySelector(".jbmore"), say = box.querySelector(".jbsay");
  const WORD = {applied: "✓ Applied", interview: "★ Interview", skipped: "Skipped"};
  let all = [], leads = [], limit = 5, first = "";
  const lbox = box.querySelector(".jbleads");
  const late = j => j.mark === "applied" && j.applied_on && (Date.now() - new Date(j.applied_on + "T12:00:00")) / 864e5 >= 7;
  const copy = async (t, b) => { try { await navigator.clipboard.writeText(t); b.textContent = "✓ Copied"; } catch { b.textContent = "Press and hold the words to copy"; } };
  const card = j => `<article class="ap jb" data-id="${esc(j.id)}">
      <div class="apwhen">${esc(j.title)}</div>
      <div class="apmeta">${esc(j.company)} · ${esc(j.place)}<br>${esc(j.pay)}</div>
      <div class="aptitle">Fit: ${esc(j.match)}%</div>
      ${j.missing ? `<div class="apmeta">Not proven yet: ${esc(j.missing)}</div>` : ""}
      <div class="apbtns">
        <a class="go" href="/api/jobs/${esc(j.id)}/resume.pdf" target="_blank" rel="noopener">Read the résumé</a>
        <a class="go" href="/api/jobs/${esc(j.id)}/cover.pdf" target="_blank" rel="noopener">Read the letter</a>
        <a class="go" href="/api/jobs/${esc(j.id)}/resume.docx" download>Word résumé</a>
        ${/^https:\/\//.test(j.apply) ? `<a class="go jbapply" href="${esc(j.apply)}" target="_blank" rel="noopener noreferrer">Open the job and apply<br>(${esc(new URL(j.apply).hostname)})</a>` : ""}
      </div>
      <div class="jbmarks" role="group" aria-label="What happened with this job">${["applied", "interview", "skipped"].map(m =>
        `<button class="chip" type="button" data-mark="${m}" aria-pressed="${j.mark === m}">${m === "applied" ? "I applied" : m === "interview" ? "Got an interview" : "Skip it"}</button>`).join("")}</div>
      ${j.answers?.length ? `<details class="apmore2"><summary>Answers for the form</summary><dl class="jbans">${j.answers.map(([q, a], i) => `<dt>${esc(q)}</dt><dd>${a.includes("[YOU]") ? "Your own answer: " + esc(a.replace("[YOU]", "").trim()) : `<span>${esc(a)}</span> <button class="chip" type="button" data-copy="${i}" aria-label="Copy the answer: ${esc(q)}">Copy</button>`}</dd>`).join("")}</dl></details>` : ""}
      ${j.practice?.length ? `<details class="apmore2"><summary>Practice for the interview</summary><ul>${j.practice.map(q => `<li>${esc(q)}</li>`).join("")}</ul></details>` : ""}
      ${late(j) ? `<div class="apmeta"><b>It has been a week.</b> <button class="chip" type="button" data-follow>Copy a follow-up note</button></div>` : ""}
      ${j.mark ? `<div class="apdone">${WORD[j.mark]}</div>` : ""}
    </article>`;
  function draw() {
    const rows = [...all].sort((a, b) => (b.id === first) - (a.id === first) || (a.mark === "skipped") - (b.mark === "skipped") || b.match - a.match);
    list.innerHTML = rows.slice(0, limit).map(card).join("") || `<p class="meta">No jobs ready yet. New ones are looked for every day.</p>`;
    more.hidden = rows.length <= limit;
    more.textContent = `Show ${rows.length - limit} more`;
  }
  box.addEventListener("click", async e => {
    if (e.target === more) { limit += 10; draw(); return; }
    const c = e.target.closest("[data-copy],[data-follow],[data-lead]");
    if (c) {
      if (c.dataset.lead) { const x = leads.find(x => x.id === c.dataset.lead); form.closest("details").open = true; form.elements.link.value = ""; form.elements.title.value = x.title; form.elements.company.value = x.company; form.elements.text.value = ""; form.scrollIntoView({block: "start"}); form.elements.text.focus(); fs.textContent = "Open the job, copy its description, and paste it here. Then tap the button."; return; }
      const x = all.find(x => x.id === c.closest(".jb").dataset.id);
      return copy(c.dataset.copy ? x.answers[+c.dataset.copy][1] : `Hello,\n\nI applied for the ${x.title} job last week and I'm still very interested. I'd be glad to answer any questions or set up a time to talk.\n\nThank you for your time.`, c);
    }
    const b = e.target.closest("[data-mark]"); if (!b) return;
    const id = b.closest(".jb").dataset.id, j = all.find(x => x.id === id), mark = j.mark === b.dataset.mark ? "" : b.dataset.mark;
    const r = await fetch("/api/jobs/mark", {method: "POST", headers: {"X-Requested-With": "printdammit", "Content-Type": "application/json"}, body: JSON.stringify({id, mark})}).catch(() => null);
    if (!r || !r.ok) { say.textContent = "That did not save. Tap it again."; return; }
    j.mark = mark; draw(); say.textContent = mark ? `Saved: ${WORD[mark]}, ${j.title}` : `Cleared: ${j.title}`;
    list.querySelector(`[data-id="${id}"] [data-mark="${b.dataset.mark}"]`)?.focus();
  });
  const form = box.querySelector(".jbask"), fs = form.querySelector("[role=status]");
  // A job link shared from another app (index.html takeShared): fill it in and make the pack.
  window.pdJobLink = url => { box.hidden = false; form.closest("details").open = true; form.elements.link.value = url; box.scrollIntoView({block: "start"}); form.requestSubmit(); };
  form.addEventListener("submit", async e => {
    e.preventDefault();
    const b = form.querySelector("button"), v = Object.fromEntries(new FormData(form)); b.disabled = true; fs.textContent = "Sending…";
    const r = await fetch("/api/jobs/ask", {method: "POST", headers: {"X-Requested-With": "printdammit", "Content-Type": "application/json"}, body: JSON.stringify(v)}).catch(() => null);
    const j = r ? await r.json().catch(() => ({})) : {}; b.disabled = false;
    if (j.need) for (const k of ["title", "company", "text"]) if (j[k]) form.elements[k].value = j[k];
    if (!r || !r.ok) { fs.textContent = j.error || "That did not send. Check your internet and try again."; return; }
    form.reset(); fs.textContent = (j.title ? `Got it: ${j.title}, ${j.company}. ` : "Got it. ") + "Your résumé and letter will be ready in a few seconds.";
    let n = 0; const had = new Set(all.map(x => x.id)), t = setInterval(async () => {
      const d = await fetch("/api/jobs", {headers: {"X-Requested-With": "printdammit"}}).then(r => r.json()).catch(() => null);
      const fresh = d && d.jobs.find(x => !had.has(x.id));
      if (fresh) { clearInterval(t); all = d.jobs; all.sort((a, b) => (b.id === fresh.id) - (a.id === fresh.id)); first = fresh.id; draw(); fs.textContent = `Ready: ${fresh.title}, ${fresh.company}. The résumé and letter are in your Downloads.`;
        for (const [i, k] of ["resume", "cover"].entries()) setTimeout(() => { const a = document.createElement("a"); a.href = `/api/jobs/${fresh.id}/${k}.pdf?save=1`; a.download = ""; document.body.append(a); a.click(); a.remove(); }, i * 1200); }
      if (++n > 90) { clearInterval(t); fs.textContent = "This is taking longer than it should. It will still show up in this list."; }
    }, 2500);
  });
  fetch("/api/jobs", {headers: {"X-Requested-With": "printdammit"}}).then(r => r.ok ? r.json() : null).then(d => {
    if (!d) return;
    all = d.jobs; leads = d.leads || []; box.hidden = false; draw();
    lbox.hidden = !leads.length;
    lbox.querySelector("div").innerHTML = leads.map(x => `<article class="ap"><div class="apwhen">${esc(x.title)}</div><div class="apmeta">${esc(x.company)} · ${esc(x.place)}${x.pay ? " · " + esc(x.pay) : ""}${x.applied ? `<br><b>You applied to this company before (${esc(x.applied)})</b>` : ""}</div>
      <div class="apbtns"><a class="go" href="${esc(x.link)}" target="_blank" rel="noopener noreferrer">Open the job</a><button class="go" type="button" data-lead="${esc(x.id)}">Make my résumé for it</button></div></article>`).join("");
  }).catch(() => {});
})();
