// ---------- 2026-11-29 step 5 (T1107): forms filled in the browser only ----------
// The list comes from forms.json. "Fill in here" appears only for entries with "local": true, set by forms_build.sh
// when a copy of the state PDF and its field list (forms_fields.js) are on this site (/forms/<id>.pdf + .fields.json). pdf-lib is self-hosted and pinned with SRI.
// Privacy: answers live only in this page's inputs; no fetch carries them, nothing is stored, Clear wipes them.
const formsPage = (() => {
  const ROOT = BASE.replace(/[^/]+\/$/, "");            // /capital/ -> / : forms are shared by every city
  const PDFLIB = {src: ROOT + "shared/pdf-lib.min.js", sri: "sha384-weMABwrltA6jWR8DDe9Jp5blk+tZQh7ugpCsF3JwSA53WZM9/14PjS5LAJNHNjAI"};
  const href = u => /^https?:\/\//i.test(u || "") ? u : "#";
  let F = [], cur = null, url = null;
  const loadLib = () => window.PDFLib ? Promise.resolve() : new Promise((ok, no) => {
    const s = document.createElement("script"); s.src = PDFLIB.src; s.integrity = PDFLIB.sri; s.crossOrigin = "anonymous";
    s.onload = ok; s.onerror = () => no(new Error("pdf-lib did not load")); document.head.append(s); });
  function list() {
    $("f-list").innerHTML = F.map(f => `<div class="ev"><b>${esc(f.title)}</b> <span class="tag">${esc(f.code)}</span>
      <div class="meta">${esc(f.what)}</div>
      <div class="acts">${f.local && f.fillable ? `<button class="calbtn" type="button" data-fill="${esc(f.id)}">Fill in here</button>`
        : f.local ? `<a class="calbtn" href="${esc(ROOT)}forms/${esc(f.id)}.pdf" target="_blank" rel="noopener">Print a blank copy</a>` : `<span class="src">Fill-in copy coming soon</span>`}
      <a href="${esc(href(f.online))}" target="_blank" rel="noopener">Apply online</a>
      <a href="${esc(href(f.official))}" target="_blank" rel="noopener">Official PDF</a>
      ${f.guide && f.guide !== f.online ? `<a href="${esc(href(f.guide))}" target="_blank" rel="noopener">How to fill it in</a>` : ""}
      <a href="${esc(BASE)}help/">Where to hand it in</a></div></div>`).join("");
  }
  function field(x, i) {
    const id = `ff${i}`, lab = esc(x.label || x.name);
    if (x.type === "check") return `<label class="keep" for="${id}"><input type="checkbox" id="${id}" data-n="${esc(x.name)}"> ${lab}</label>`;
    if (x.type === "radio") return `<fieldset><legend>${lab}</legend>${x.options.map((o, j) =>
      `<label class="keep"><input type="radio" name="${id}" value="${esc(o)}" data-n="${esc(x.name)}"> ${esc(o)}</label>`).join("")}</fieldset>`;
    if (x.type === "select") return `<label for="${id}">${lab}</label><select id="${id}" data-n="${esc(x.name)}"><option value=""></option>${x.options.map(o => `<option>${esc(o)}</option>`).join("")}</select>`;
    const ml = x.max ? ` maxlength="${x.max}"` : "";
    return x.multi ? `<label for="${id}">${lab}</label><textarea class="sq" id="${id}" rows="3" autocomplete="off" data-n="${esc(x.name)}"${ml}></textarea>`
                   : `<label for="${id}">${lab}</label><input class="sq" id="${id}" autocomplete="off" spellcheck="false" data-n="${esc(x.name)}"${ml}>`;
  }
  async function fill(id) {
    cur = F.find(f => f.id === id); if (!cur) return;
    const r = await fetch(ROOT + `forms/${id}.fields.json`, {cache: "no-store"}); const meta = await r.json();
    $("f-title").textContent = `${cur.title} (${cur.code})`;
    $("f-note").textContent = meta.fields.length ? `${meta.fields.length} boxes on ${meta.pages} pages. Leave any box empty that you'd rather write by hand.` : "This form has no boxes to type in. Make my PDF gives you the blank form to print.";
    const byPage = {}; meta.fields.forEach((x, i) => (byPage[x.page || 0] ||= []).push(field(x, i)));
    $("f-fields").innerHTML = Object.entries(byPage).map(([p, xs], k) => `<details class="fpage"${k === 0 ? " open" : ""}><summary>Page ${p || "?"} (${xs.length})</summary><div class="fgrid">${xs.join("")}</div></details>`).join("");
    $("f-list").hidden = true; $("f-fill").hidden = false; $("f-out").textContent = ""; $("f-title").focus();
  }
  function clear() {
    for (const el of $("f-fields").querySelectorAll("input, textarea, select")) { if (el.type === "checkbox" || el.type === "radio") el.checked = false; else el.value = ""; }
    if (url) { URL.revokeObjectURL(url); url = null; }
    $("f-out").textContent = "Your answers are cleared.";
  }
  async function make() {
    $("f-out").textContent = "Making your PDF…";
    try {
      await loadLib();
      const bytes = await (await fetch(ROOT + `forms/${cur.id}.pdf`)).arrayBuffer();
      const doc = await PDFLib.PDFDocument.load(bytes, {ignoreEncryption: true});
      let form = null; try { form = doc.getForm(); } catch { /* no form: blank copy */ }
      if (form) for (const el of $("f-fields").querySelectorAll("[data-n]")) {
        const f = form.getFieldMaybe ? form.getFieldMaybe(el.dataset.n) : form.getField(el.dataset.n);
        if (!f) continue;
        if (el.type === "checkbox") { el.checked ? f.check() : f.uncheck(); }
        else if (el.type === "radio") { if (el.checked) f.select(el.value); }
        else if (el.tagName === "SELECT") { if (el.value) f.select(el.value); }
        else if (el.value) f.setText(el.value);
      }
      const out = await doc.save({updateFieldAppearances: true});
      if (url) URL.revokeObjectURL(url);
      url = URL.createObjectURL(new Blob([out], {type: "application/pdf"}));
      $("f-out").innerHTML = `Ready. <a href="${url}" target="_blank" rel="noopener">Open it to print</a> · <a href="${url}" download="${esc(cur.code)}-filled.pdf">Save it</a>. It exists only on this phone.`;
    } catch (e) {
      $("f-out").textContent = "The PDF could not be made on this phone. Use Official PDF to print it blank, or Apply online.";
    }
  }
  async function open() {
    $("p-forms").addEventListener("click", e => {
      const b = e.target.closest("button"); if (!b) return;
      if (b.dataset.fill) fill(b.dataset.fill);
      else if (b.id === "f-make") make();
      else if (b.id === "f-clear") clear();
      else if (b.id === "f-back") { clear(); $("f-fill").hidden = true; $("f-list").hidden = false; $("f-out").textContent = ""; }
    });
    addEventListener("pagehide", () => { if (url) URL.revokeObjectURL(url); });
    try {
      F = (await (await fetch(BASE + "forms.json", {cache: "no-store"})).json()).filter(f => !f.verify_by || new Date(f.verify_by) > Date.now());
    } catch { F = []; }
    list();
  }
  return {open};
})();
if (PART === "forms") formsPage.open();
