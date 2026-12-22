// find.js (2026-12-21, ticket 1413): "Find my papers" for Print Dammit. Used on the home page (#find group) and on
// the full page /find. Live search (300 ms after typing stops; Enter = now), the X clears and leaves search, a tap
// outside an empty box leaves search. Cards show the page that matched, with its phone/address/hours in bold.
// Tap a card = viewer with big pages, Print (1-5 copies), Share, Download, then "Did it come out right?".
// All text from the server is escaped before it goes into the page.
(() => {
  const $ = (s, r = document) => r.querySelector(s);
  const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}[c]));
  const marked = s => esc(s).replace(/\x01/g, "<mark>").replace(/\x02/g, "</mark>");
  const post = (url, body) => fetch(url, {method: "POST", headers: {"Content-Type": "application/json",
    "X-Requested-With": "printdammit"}, body: JSON.stringify(body || {})}).then(r => r.json().catch(() => ({})));
  const ICON = {phone: "☎", email: "✉", website: "🌐", hours: "🕘", address: "📍", zip: "📮", name: "👤", appointment: "📅"};
  const box = $("#findq"); if (!box) return;
  const full = document.body.classList.contains("findpage");
  const out = $("#results"), stat = $("#fstatus"), like = $("#flike");
  let timer, last = "", lastQ = "";
  let VIS = {};                                       // "file|page|appt|kind" -> latest mark (household-shared)
  const loadVis = () => fetch("/api/visits").then(r => r.ok ? r.json() : []).catch(() => [])
    .then(l => { VIS = {}; l.forEach(v => VIS[[v.file_id, v.page, v.appt, v.kind].join("|")] = v); });
  let visReady = loadVis();

  // 12-21 (Jason: "calendar ics events to import"): an appointment time gets "Add to my calendar" -> a .ics file the
  // phone/PC calendar opens. Floating local time (her own clock), 1 hour; title = the paper, place = an address on the
  // same page, notes = phone + website. A date that cannot be read gets no button (never a wrong date).
  function apptDate(s) {
    let t = s.replace(/\b(?:Mon|Tue|Wed|Thu|Fri|Sat|Sun)[a-z]*\.?,?\s*/i, "").replace(/\s+(?:at|from)\s+|\s*@\s*/i, " ")
      .replace(/(\d)(st|nd|rd|th)\b/i, "$1").replace(/([ap])\.?m\.?/gi, "$1m");
    let endH = null;                                   // "10am-2pm" / "10 to 2 pm": keep the start, remember the end
    const rg = t.match(/(\d{1,2})(?::(\d{2}))?\s*([ap]m)?\s*(?:-|–|to)\s*(\d{1,2})(?::(\d{2}))?\s*([ap]m)?$/i);
    if (rg) {
      const ea = (rg[6] || "").toLowerCase(), sa = (rg[3] || "").toLowerCase() || (ea === "pm" && +rg[1] > +rg[4] ? "am" : ea);
      endH = [(+rg[4] % 12) + (ea === "pm" ? 12 : 0), +(rg[5] || 0)];
      t = t.slice(0, rg.index) + `${rg[1]}:${rg[2] || "00"} ${sa}`;
    }
    t = t.replace(/\b(\d{1,2})\s*([ap]m)$/i, "$1:00 $2");
    const hasYear = /\b\d{4}\b/.test(t) || /\d{1,2}\/\d{1,2}\/\d{2,4}/.test(t);
    let d = new Date(hasYear ? t : t.replace(/^(\D+\s+\d{1,2})/, `$1, ${new Date().getFullYear()}`));
    if (isNaN(d)) return null;
    if (!hasYear && d < Date.now() - 864e5) d.setFullYear(d.getFullYear() + 1);
    if (endH) { const e = new Date(d); e.setHours(endH[0], endH[1]); if (e > d) d.end = e; }
    return d;
  }
  // 12-21 (Jason): how often it repeats, from words on the same page ("monthly", "every 3 months", "follow up in
  // 6 weeks"). Returns [amount, "d"|"m"] or null = once.
  function every(d) {
    const r = ((d.find(x => x.kind === "repeat") || {}).value || "").toLowerCase();
    if (!r) return null;
    const nth = r.match(/(1st|2nd|3rd|4th|first|second|third|fourth|last)\s+(mon|tues|wednes|thurs|fri|satur|sun)day/);
    if (nth) return [{"1st": 1, first: 1, "2nd": 2, second: 2, "3rd": 3, third: 3, "4th": 4, fourth: 4, last: -1}[nth[1]],
      "n", ["sun", "mon", "tues", "wednes", "thurs", "fri", "satur"].indexOf(nth[2])];
    const n = +(r.match(/\d+/) || [1])[0];
    if (/other\s+week|bi-?weekly/.test(r)) return [14, "d"];
    if (/week/.test(r)) return [7 * n, "d"];
    if (/day/.test(r)) return [n, "d"];
    if (/quarter/.test(r)) return [3, "m"];
    if (/month/.test(r)) return [/other/.test(r) ? 2 : n, "m"];
    if (/year|annual/.test(r)) return [12 * n, "m"];
    return null;
  }
  function nthDay(y, m, k, wd, t) {        // k-th weekday wd of month m (k=-1: last), at the time of day of t
    const x = k > 0 ? new Date(y, m, 1) : new Date(y, m + 1, 0);
    while (x.getDay() !== wd) x.setDate(x.getDate() + (k > 0 ? 1 : -1));
    if (k > 0) x.setDate(x.getDate() + 7 * (k - 1));
    x.setHours(t.getHours(), t.getMinutes(), 0, 0);
    return x;
  }
  function nextAfter(w, ev) {
    if (ev[1] === "n") {                     // "every 3rd Saturday": this month's, else next month's
      const now = new Date();
      for (let i = 0; i < 3; i++) { const x = nthDay(now.getFullYear(), now.getMonth() + i, ev[0], ev[2], w); if (x > now) return x; }
    }
    const x = new Date(w);
    for (let i = 0; i < 500 && x < Date.now(); i++) ev[1] === "d" ? x.setDate(x.getDate() + ev[0]) : x.setMonth(x.getMonth() + ev[0]);
    return x;
  }
  const day = x => x.toLocaleString([], {weekday: "short", month: "short", day: "numeric", year: "numeric", hour: "numeric", minute: "2-digit"});
  function icsFor(when, d, title) {
    const p = n => String(n).padStart(2, "0");
    const f = x => `${x.getFullYear()}${p(x.getMonth() + 1)}${p(x.getDate())}T${p(x.getHours())}${p(x.getMinutes())}00`;
    const e = when.end || new Date(when.getTime() + 36e5);
    const one = k => (d.find(x => x.kind === k) || {}).value || "";
    const clean = s => String(s).replace(/[\\;,]/g, m => "\\" + m).replace(/\r?\n/g, " ");
    const notes = [one("phone") && "Phone " + one("phone"), one("website")].filter(Boolean).join("  ");
    return ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Print Dammit//EN", "BEGIN:VEVENT",
      `UID:${Date.now()}-${Math.random().toString(36).slice(2)}@printdammit`, `DTSTAMP:${f(new Date())}`,
      `DTSTART:${f(when)}`, `DTEND:${f(e)}`, `SUMMARY:${clean(title || "Appointment")}`,
      one("address") ? `LOCATION:${clean(one("address"))}` : "", notes ? `DESCRIPTION:${clean(notes)}` : "",
      "BEGIN:VALARM", "TRIGGER:-PT2H", "ACTION:DISPLAY", "DESCRIPTION:Appointment", "END:VALARM",
      "END:VEVENT", "END:VCALENDAR"].filter(Boolean).join("\r\n");
  }
  document.addEventListener("click", e => {
    const b = e.target.closest("[data-ics]"); if (!b) return;
    e.preventDefault(); e.stopPropagation();
    const a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob([b.dataset.ics], {type: "text/calendar"}));
    a.download = "appointment.ics"; document.body.append(a); a.click(); a.remove();
  }, true);
  function detList(d, title, fid, page) {
    if (!d || !d.length) return "";
    return `<ul class="det">${d.filter(x => x.kind !== "repeat").map(x => {
      const v = esc(x.value);
      const link = x.kind === "phone" ? `<a href="tel:${esc(x.value.replace(/[^0-9+]/g, ""))}">${v}</a>`
        : x.kind === "email" ? `<a href="mailto:${v}">${v}</a>`
        : x.kind === "website" ? `<a href="${/^https?:\/\//i.test(x.value) ? "" : "https://"}${v}" target="_blank" rel="noopener noreferrer">${v}</a>` : v;
      const w = x.kind === "appointment" ? apptDate(x.value) : null;
      return `<li>${ICON[x.kind] || "•"} ${link}${w ? follow(w, x.value, d, title, fid, page) : ""}</li>`;
    }).join("")}</ul>`;
  }
  // Past date: ❌ + what to do next. Repeats: the next likely date + 🟡 "call to check" -> ✅ once she confirms.
  // "⭐ We went": 1-5 stars + optional note. Everything is a button with words, never colour alone.
  function follow(w, appt, d, title, fid, page) {
    const key = [fid, page, appt].join("|"), went = VIS[key + "|went"], ok = VIS[key + "|confirmed"];
    const one = k => (d.find(x => x.kind === k) || {}).value || "";
    const ev = every(d), data = `data-fid="${fid}" data-page="${page}" data-appt="${esc(appt)}"`;
    const who = esc(title || "them"), where = one("address") ? ` at ${esc(one("address"))}` : "";
    const call = one("phone") ? `<a href="tel:${esc(one("phone").replace(/[^0-9+]/g, ""))}">Call ${esc(one("phone"))}</a>` : "Call";
    const often = ev ? `🔁 Repeats ${esc(((d.find(x => x.kind === "repeat") || {}).value || "").toLowerCase())}. ` : "";
    let h = "";
    if (w > Date.now()) {
      h = `<button class="chip ics" data-ics="${esc(icsFor(w, d, title))}">📅 Add to my calendar</button>`;
      if (ev) h += `<span class="fu">${often}</span>`;
    } else {
      const nx = ev ? nextAfter(w, ev) : null;
      h = `<span class="fu past">❌ This date has passed.</span>`;
      if (ok) h += `<span class="fu yes">✅ Next one confirmed${ok.next ? ": " + esc(ok.next) : ""} (${esc(ok.when)}).</span>`;
      else if (nx) h += `<span class="fu check">🟡 ${often}Next one is likely <b>${esc(day(nx))}</b>. ${call} to check with ${who}${where}.</span>
        <button class="chip ics" data-ics="${esc(icsFor(nx, d, title))}">📅 Add the next one</button>
        <button class="chip" data-visit="confirmed" data-next="${esc(day(nx))}" ${data}>✅ I called, it's set</button>`;
      else h += `<span class="fu check">🟡 If you missed it, ${call.replace("Call", "call")} ${who}${where} to reschedule or ask when the next one is.</span>
        <button class="chip" data-visit="confirmed" ${data}>✅ I called, it's set</button>`;
      h += went ? `<span class="fu yes">${"★".repeat(went.stars)}${"☆".repeat(5 - went.stars)} We went${went.note ? ": " + esc(went.note) : ""}</span>`
        : `<button class="chip" data-visit="went" ${data}>⭐ We went</button>`;
    }
    return `<div class="follow">${h}</div>`;
  }
  // Buttons inside a card must not open the viewer: capture phase, stop here.
  document.addEventListener("click", async e => {
    const b = e.target.closest("[data-visit],[data-star],[data-vsave]"); if (!b) return;
    e.preventDefault(); e.stopPropagation();
    const box = b.closest(".follow"), base = b.closest("[data-fid]") || box.querySelector("[data-fid]");
    const body = {file_id: +base.dataset.fid, page: +base.dataset.page, appt: base.dataset.appt};
    if (b.dataset.visit === "went") {                     // show the stars + note in place
      box.insertAdjacentHTML("beforeend", `<div class="rate" ${b.outerHTML.match(/data-fid="[^"]*" data-page="[^"]*" data-appt="[^"]*"/)[0]}>
        <span>How was it?</span>${[1, 2, 3, 4, 5].map(n => `<button class="star" data-star="${n}" aria-label="${n} star${n > 1 ? "s" : ""}">☆</button>`).join("")}
        <input class="vnote" maxlength="500" placeholder="Anything to remember? (optional)" aria-label="Note about the visit">
        <button class="chip" data-vsave>Save</button></div>`);
      b.remove(); return;
    }
    if (b.dataset.star) {
      const r = b.closest(".rate"); r.dataset.stars = b.dataset.star;
      r.querySelectorAll(".star").forEach(s => { s.textContent = +s.dataset.star <= +b.dataset.star ? "★" : "☆"; s.setAttribute("aria-pressed", +s.dataset.star <= +b.dataset.star); });
      return;
    }
    if ("vsave" in b.dataset) {
      const r = b.closest(".rate");
      if (!r.dataset.stars) { b.textContent = "Pick 1 to 5 stars first"; return; }
      Object.assign(body, {kind: "went", stars: +r.dataset.stars, note: r.querySelector(".vnote").value});
    } else Object.assign(body, {kind: "confirmed", next: b.dataset.next || ""});
    b.disabled = true; b.textContent = "Saving…";
    const res = await post("/api/visits", body);
    if (!res.ok) { b.disabled = false; b.textContent = "Didn't save. Tap to try again."; return; }
    await loadVis();
    box.outerHTML = `<div class="follow"><span class="fu yes">${body.kind === "went" ? "★".repeat(body.stars) + "☆".repeat(5 - body.stars) + " Saved. Thank you!" : "✅ Saved: next one confirmed."}</span></div>`;
  }, true);
  document.addEventListener("keydown", e => { if (e.target.closest && e.target.closest(".rate")) e.stopPropagation(); }, true);

  function enter() { document.body.classList.add("searching"); }
  function leave() {
    clearTimeout(timer); box.value = ""; last = ""; out.innerHTML = ""; like.innerHTML = ""; stat.textContent = "";
    if (!full) document.body.classList.remove("searching");
    loadUsual();
  }

  async function search(q) {
    q = q.trim();
    if (q === last) return;
    last = q;
    if (q.length < 2) { out.innerHTML = ""; like.innerHTML = ""; stat.textContent = ""; return; }
    enter();
    stat.textContent = "Looking…";
    search.ctl?.abort();                  // she kept typing: drop the old request so the Pi does less work
    const ctl = search.ctl = new AbortController();
    const r = await fetch("/api/find?q=" + encodeURIComponent(q), {signal: ctl.signal}).then(r => r.json()).catch(() => null);
    if (q !== last) return;              // she kept typing
    if (!r) { stat.textContent = "Search isn't answering. Try again in a minute."; return; }
    lastQ = q;
    await visReady;
    const n = r.results.length;
    stat.textContent = n ? `${n} page${n > 1 ? "s" : ""} found for “${q}”` : `Nothing found for “${q}”. Try a shorter word or a name.`;
    out.innerHTML = r.results.map(h => `
      <div class="hit" role="button" tabindex="0" data-id="${h.id}" data-page="${h.page}">
        <span class="pic"><img loading="lazy" decoding="async" width="600" height="776" alt="" src="/api/paper/${h.id}/p${h.page}.webp?v=2"><span>page ${h.page} of ${h.pages}</span></span>
        <span><h3>${esc(h.title)}</h3><span class="when">${esc(h.date || "")}</span>
        <p>${marked(h.snippet)}</p>${detList(h.details, h.title, h.id, h.page)}${h.note ? `<div class="why">${esc(h.note)}</div>` : ""}</span>
      </div>`).join("");
    let extra = "";
    if (r.like.length) extra += `<div class="like"><h3>Names like it</h3><div class="usual">${r.like.map(l =>
      `<button class="chip" data-q="${esc(l.word)}">${esc(l.word)}</button>`).join("")}</div></div>`;
    if (r.related.length) extra += `<div class="like"><h3>Papers that go with these</h3><div class="usual">${r.related.map(l =>
      `<button class="chip" data-id="${l.id}" data-page="1">${esc(l.title)}</button>`).join("")}</div></div>`;
    like.innerHTML = extra;
  }

  async function loadUsual() {
    const u = $("#usual"); if (!u) return;
    const list = await fetch("/api/find/usual").then(r => r.json()).catch(() => []);
    u.innerHTML = list.map(q => `<span class="chip"><button class="forget" aria-label="Forget ${esc(q)}" data-forget="${esc(q)}">✕</button><b data-q="${esc(q)}" role="button" tabindex="0">${esc(q)}</b></span>`).join("");
  }

  box.addEventListener("input", () => { clearTimeout(timer); if (box.value.trim().length >= 2) enter(); timer = setTimeout(() => search(box.value), 300); });
  box.addEventListener("keydown", e => { if (e.key === "Enter") { e.preventDefault(); clearTimeout(timer); last = ""; search(box.value); } if (e.key === "Escape") leave(); });
  $("#findx").addEventListener("click", () => { leave(); box.focus(); });
  $("#findgo")?.addEventListener("click", () => { last = ""; search(box.value); });
  document.addEventListener("click", e => {
    const t = e.target;
    if (t.closest("a")) return;          // tap-to-call / mail links inside a card work on their own
    const q = t.closest("[data-q]"); if (q) { box.value = q.dataset.q; last = ""; search(q.dataset.q); return; }
    const f = t.closest("[data-forget]"); if (f) { post("/api/find/forget", {q: f.dataset.forget}).then(loadUsual); return; }
    const h = t.closest("[data-id]"); if (h) { open(+h.dataset.id, +h.dataset.page); return; }
    if (!full && !box.value.trim() && !t.closest("#find") && !t.closest("#viewer")) leave();
  });

  document.addEventListener("keydown", e => {
    const h = e.target.matches && e.target.matches('[role="button"][data-id]') ? e.target : null;   // the card itself, not a button inside it
    if (h && (e.key === "Enter" || e.key === " ")) { e.preventDefault(); open(+h.dataset.id, +h.dataset.page); }
  });


  // ---- Share page (12-21, Jason: "open it once, then Share as a separate page ... share to where next") ----------
  // One page of big choices. After each share it stays open and asks "who's next?", so Mom can send the same paper to
  // Messages, then Messenger, then Jason, one tap each (phones only open their share row on a tap).
  // Direct Messenger/Text links would need a public link to the paper: not built (needs Jason's OK, see ticket).
  const sheet = document.createElement("dialog"); sheet.id = "sharesheet"; document.body.append(sheet);
  let who = null;   // {me, others, device} from the server; also sets the page colours and device-only steps
  async function people() {
    if (!who) {
      who = await fetch("/api/share/inbox").then(r => r.ok ? r.json() : {}).catch(() => ({}));
      if (who.me) { localStorage.pdWho = who.me; if (!window.pdPage) document.documentElement.dataset.who = who.me; }
      if (who.device) { localStorage.pdDev = document.documentElement.dataset.dev = who.device; }
    }
    return who;
  }
  people();
  window.pdShareSheet = async ({kind, ref, page = 1, title = "paper", fileUrl}) => {
    const o = (await people()).others || ["Jason"], name = String(title).replace(/[^\w .-]/g, "").trim() || "paper";
    sheet.innerHTML = `<h3>Share “${esc(title)}”</h3>
      <p class="sstat" role="status" aria-live="polite">Pick where it goes. You can pick more than one, one at a time.</p>
      <div class="sgrid">
        <fieldset class="sto"><legend>Send it to (tick one or more):</legend>
          ${o.map(n => `<label><input type="checkbox" value="${esc(n)}"${(window.pdAskFrom || []).includes(n) ? " checked" : ""}> ${{Mom: "💜", Zanetta: "🩷", Jason: "❤️"}[n] || "💜"} ${esc(n)}</label>`).join("")}
          <button class="go" data-s="send">💌 Send to the ones ticked</button></fieldset>
        <fieldset class="sout"><legend>Or email it to someone else:</legend>
          <input type="email" inputmode="email" autocomplete="email" placeholder="their email address" aria-label="Their email address" list="pdoutlist">
          <datalist id="pdoutlist">${(JSON.parse(localStorage.pdOut || "[]")).map(a => `<option value="${esc(a)}">`).join("")}</datalist>
          <button class="go" data-s="out">✉ Email it to them</button></fieldset>
        <button class="go" data-s="apps">📤 Text, Messenger, email…</button>
        ${kind === "item" ? `<button class="go" data-s="mail">✉ Email it to me</button>` : ""}
        <a class="go" data-s="save" href="${esc(fileUrl)}" download="${esc(name)}.pdf">⬇ Save to this phone</a>
        <button class="link" data-s="close">Close</button>
      </div>`;
    const stat = $(".sstat", sheet);
    const done = (b, msg) => { b.textContent = msg; stat.textContent = "✓ Done. Who's next? Pick another, or Close."; };
    sheet.onclick = async e => {
      const b = e.target.closest("[data-s]"); if (!b) return;
      const s = b.dataset.s;
      if (s === "close") return sheet.close();
      if (s === "save") return done(b, "✓ Saved");
      if (b.disabled) return;
      b.disabled = true;
      if (s === "send") {
        const to = [...sheet.querySelectorAll(".sto input:checked")].map(x => x.value);
        if (!to.length) { b.disabled = false; stat.textContent = "Tick who it goes to first."; return; }
        const r = await post("/api/share/send", {kind, ref: String(ref), page, to});
        r.ok ? done(b, `✓ Sent to ${r.to}`) : (b.disabled = false, stat.textContent = r.error || "Did not send. Tap to try again.");
      } else if (s === "out") {
        const inp = $(".sout input", sheet), to = inp.value.trim();
        if (!inp.checkValidity() || !to) { b.disabled = false; stat.textContent = "Type their email address first."; inp.focus(); return; }
        const r = await post("/api/share/out", {kind, ref: String(ref), email: to});
        if (r.ok) {
          localStorage.pdOut = JSON.stringify([to, ...JSON.parse(localStorage.pdOut || "[]").filter(a => a !== to)].slice(0, 8));
          done(b, "✓ On its way to " + to); inp.value = ""; b.disabled = false; b.textContent = "✉ Email it to someone else too";
        } else { b.disabled = false; stat.textContent = r.error || "Did not send. Tap to try again."; }
      } else if (s === "mail") {
        const r = await post("/api/scan/email", {id: ref});
        r.ok ? done(b, "✓ On its way to your email") : (b.disabled = false, stat.textContent = "Did not send. Tap to try again.");
      } else if (s === "apps") {
        try {
          const file = new File([await fetch(fileUrl).then(r => r.blob())], name + ".pdf", {type: "application/pdf"});
          if (navigator.canShare && navigator.canShare({files: [file]})) {
            await navigator.share({files: [file], title});
            b.textContent = "📤 Share to another app too"; stat.textContent = "✓ Shared. Who's next? Pick another, or Close.";
          } else stat.textContent = "This browser can't open the phone's share list. Use Save, then share from your files.";
        } catch (_) { stat.textContent = "Closed without sharing. Tap again any time."; }
        b.disabled = false;
      }
    };
    sheet.showModal();
  };


  // ---- Fix the words (12-21, plan G4): the paper's text as boxes she can change, saved as a clean new PDF copy ----
  const ed = document.createElement("dialog"); ed.id = "editor"; document.body.append(ed);
  async function fixWords(id) {
    const r = await fetch(`/api/paper/${id}/text`).then(r => r.ok ? r.json() : null).catch(() => null);
    if (!r) return;
    const row = b => `<div class="eb" data-t="${b.t}"><textarea rows="${Math.min(12, Math.max(b.t === "h" ? 1 : 2, Math.ceil(b.text.length / 34)))}"
        aria-label="${b.t === "h" ? "Heading" : "Paragraph"}">${esc(b.text)}</textarea><button class="link del" aria-label="Remove this part">✕</button></div>`;
    ed.innerHTML = `<div class="ebar"><h3>✏️ Fix the words</h3>
        <p class="meta">Change any words, then tap <b>Save a new copy</b>. Your original paper stays as it was.</p>
        <label class="etitle">Title <input value="${esc(r.title)}" aria-label="Title"></label></div>
      <div class="eblocks">${r.blocks.map(row).join("")}</div>
      <div class="ebtns"><button class="go add">+ Add a paragraph</button><button class="go save">💾 Save a new copy</button>
        <button class="link cancel">Cancel</button></div><p class="estat" role="status" aria-live="polite"></p>`;
    const stat = $(".estat", ed);
    ed.onclick = async e => {
      const t = e.target;
      if (t.closest(".del")) { t.closest(".eb").remove(); return; }
      if (t.closest(".add")) { $(".eblocks", ed).insertAdjacentHTML("beforeend", row({t: "p", text: ""})); $(".eblocks .eb:last-child textarea", ed).focus(); return; }
      if (t.closest(".cancel")) { ed.close(); return; }
      if (!t.closest(".save")) return;
      const btn = t.closest(".save"); btn.disabled = true; stat.textContent = "Making your new copy… (about 10 seconds)";
      const blocks = [...ed.querySelectorAll(".eb")].map(b => ({t: b.dataset.t, text: b.querySelector("textarea").value}));
      const res = await post(`/api/paper/${id}/edit`, {title: $(".etitle input", ed).value, blocks});
      btn.disabled = false;
      if (!res.id) { stat.textContent = res.error || "That did not save. Try again."; return; }
      $(".ebtns", ed).innerHTML = `<a class="go" href="/api/file/${res.id}" target="_blank" rel="noopener">📄 Look at it</a>
        <button class="go shareit">📤 Share it</button><button class="link cancel">Done</button>`;
      stat.textContent = `Saved as “${res.name}”. It is in your print list, ready to print.`;
      $(".shareit", ed).onclick = () => window.pdShareSheet({kind: "item", ref: res.id, title: res.name, fileUrl: `/api/file/${res.id}`});
    };
    ed.showModal();
  }

  // ---- viewer ----
  const dlg = document.createElement("dialog"); dlg.id = "viewer"; document.body.append(dlg);
  async function open(id, page) {
    if (lastQ) post("/api/find/opened", {q: lastQ});
    const p = await fetch(`/api/paper/${id}`).then(r => r.ok ? r.json() : null).catch(() => null);
    if (!p) return;
    const pages = Array.from({length: p.pages}, (_, i) => i + 1);
    dlg.innerHTML = `<div class="vbar"><h3>${esc(p.title)}</h3>
        <button class="back">⬅ Back</button><button class="print">🖨️ Print</button>
        <button class="share">📤 Share</button><button class="fixw">✏️ Fix the words</button><a class="btn" href="/api/paper/${id}.pdf">⬇ Download</a></div>
      <div class="vmore"></div>
      <div class="vpages">${pages.map(n => `<div class="vpage" id="vp${n}"><div class="num">Page ${n} of ${p.pages}</div>
        <img loading="${Math.abs(n - page) < 2 ? "eager" : "lazy"}" decoding="async" width="1105" height="1430" alt="Page ${n}" src="/api/paper/${id}/big${n}.jpg">
        ${(p.details[n] || []).length ? `<div class="det">${detList(p.details[n], p.title, id, n)}</div>` : ""}</div>`).join("")}</div>`;
    dlg.showModal();
    setTimeout(() => $("#vp" + page, dlg)?.scrollIntoView(), 50);
    const more = $(".vmore", dlg);
    $(".back", dlg).onclick = () => dlg.close();
    $(".print", dlg).onclick = () => {
      more.innerHTML = `<div class="copies"><span style="align-self:center;font-size:18px">How many copies?</span>${[1, 2, 3, 4, 5].map(n => `<button data-n="${n}">${n}</button>`).join("")}</div>`;
      more.querySelectorAll("[data-n]").forEach(b => b.onclick = async () => {
        more.innerHTML = `<div class="came">Sending to the printer…</div>`;
        const r = await post(`/api/paper/${id}/print`, {copies: +b.dataset.n});
        if (!r.ok) { more.innerHTML = `<div class="came">${esc(r.error || "The printer didn't take it.")} Check the printer box on the home page.</div>`; return; }
        cameOut(more, id, page);
      });
    };
    $(".fixw", dlg).onclick = () => fixWords(id);
    $(".share", dlg).onclick = () => window.pdShareSheet({kind: "paper", ref: String(id), page, title: p.title, fileUrl: `/api/paper/${id}.pdf`});
  }

  function cameOut(more, id, page) {
    more.innerHTML = `<div class="came"><strong>Did it come out right?</strong>
      <div class="row" style="margin-top:8px"><button class="yes">👍 Yes</button><button class="no">👎 Not quite</button></div></div>`;
    $(".yes", more).onclick = () => { post(`/api/paper/${id}/feedback`, {kind: "good", page}); more.innerHTML = `<div class="came">Good. Thanks!</div>`; };
    $(".no", more).onclick = () => {
      $(".came", more).innerHTML = `<strong>What was wrong?</strong><div class="whats">
        <button data-k="cut off">Cut off</button><button data-k="size">Too small or too big</button>
        <button data-k="wrong info">Wrong info</button><button data-k="missing">Missing something</button></div>
        <label style="margin-top:10px">Tell me what (if you want)<textarea rows="2" style="width:100%;font-size:17px"></textarea></label>
        <div class="fix" hidden style="margin-top:8px"><label>Fix or add a detail<select><option value="phone">Phone</option>
        <option value="address">Address</option><option value="name">Name</option><option value="hours">Hours</option>
        <option value="email">Email</option></select><input style="width:100%" placeholder="Type it here"></label></div>
        <div class="row" style="margin-top:8px"><button class="yes">Send</button></div>`;
      let kind = "other";
      more.querySelectorAll("[data-k]").forEach(b => b.onclick = () => {
        kind = b.dataset.k; more.querySelectorAll("[data-k]").forEach(x => x.style.outline = x === b ? "3px solid var(--bolt)" : "");
        $(".fix", more).hidden = !(kind === "wrong info" || kind === "missing");
      });
      $(".yes", more).onclick = () => {
        const v = $(".fix input", more).value.trim();
        post(`/api/paper/${id}/feedback`, {kind, page, text: $("textarea", more).value,
          fix: v ? {kind: $(".fix select", more).value, value: v} : null});
        more.innerHTML = `<div class="came">Thanks. Jason's helper will use this to do better next time.</div>`;
      };
    };
  }


  // LAVENDER-12-21: Ask about my papers. The question is saved on the Pi; Hermes on the home PC answers it (pull
  // bridge), using only the pages her own search found. PC off = the question waits and she is told so plainly.
  const askq = $("#askq"), askout = $("#askout");
  async function ask() {
    const q = askq.value.trim(); if (q.length < 3) { askq.focus(); return; }
    askout.innerHTML = `<div class="answer">Thinking about “${esc(q)}”… this takes about 15 seconds.</div>`;
    const r = await post("/api/ask", {q});
    if (!r.id) { askout.innerHTML = `<div class="answer">${esc(r.error || "That didn't go through. Try again.")}</div>`; return; }
    const cards = r.cards || [];
    const chips = list => list.length ? `<div class="usual">${list.map(c =>
      `<button class="chip" data-id="${c.id}" data-page="${c.page}">📄 ${esc(c.title)} · page ${c.page}</button>`).join("")}</div>` : "";
    for (let i = 0; i < 60; i++) {
      await new Promise(ok => setTimeout(ok, 2000));
      const a = await fetch("/api/ask/" + r.id).then(x => x.json()).catch(() => ({}));
      if (a.status === "answered") {
        const used = (a.cites || []).map(n => cards[n - 1]).filter(Boolean);
        askout.innerHTML = `<div class="answer">${esc(a.answer)}</div>${chips(used.length ? used : cards.slice(0, 3))}`;
        return;
      }
      if (a.status === "failed") { askout.innerHTML = `<div class="answer">I couldn't answer that one. Try the search box above.</div>${chips(cards.slice(0, 3))}`; return; }
      if (i === 12 && a.status === "pending")
        askout.innerHTML = `<div class="answer">The home computer is asleep right now. Here are the papers that look closest:</div>${chips(cards.slice(0, 3))}`;
    }
  }
  if (askq) { $("#askgo").addEventListener("click", ask); askq.addEventListener("keydown", e => { if (e.key === "Enter") { e.preventDefault(); ask(); } }); }

  loadUsual();
  const q0 = new URLSearchParams(location.search).get("q");
  if (q0) { box.value = q0; search(q0); }
})();
