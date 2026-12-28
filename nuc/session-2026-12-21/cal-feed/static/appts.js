// 12-22 "My appointments" on the home page (ticket P1-OPS-print-dammit-calendar-feed-va-voc).
// Jason: Mom sees hers and Jason sees both, then "She can see mine with a filter and so can i"; single events go into
// a calendar only when someone taps (Proton imports one-event .ics files; Google gets its own pre-filled form).
// Data: GET /api/appts (cal.py). "Added" is remembered per person: POST /api/appts/added. Casey: 403 -> stays hidden.
(() => {
  const box = document.getElementById("appts");
  if (!box) return;
  const H = {"X-Requested-With": "printdammit", "Content-Type": "application/json"};
  const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}[c]));
  const list = box.querySelector(".apl"), more = box.querySelector(".apmore"), chips = box.querySelector(".apchips");
  let all = [], me = "", show = "", limit = 6;

  function when(a) {
    const d = new Date(a.date + "T12:00:00");
    let s = d.toLocaleDateString("en-US", {weekday: "short", month: "short", day: "numeric"});
    if (a.start) {
      const [h, m] = a.start.split(":").map(Number);
      s += " · " + new Date(2000, 0, 1, h, m).toLocaleTimeString("en-US", {hour: "numeric", minute: "2-digit"});
    }
    return s;
  }

  function card(a) {
    const off = a.status === "cancelled";
    const digits = (a.phone || "").replace(/[^0-9+]/g, "");   // several numbers in one field = plain text (12-22)
    const tel = !a.phone ? "" : digits.length >= 10 && digits.length <= 12 ? `<a href="tel:${esc(digits)}">${esc(a.phone)}</a>` : esc(a.phone);
    const where = /^https?:\/\//.test(a.place) ? `<a href="${esc(a.place)}" target="_blank" rel="noopener noreferrer">Join online</a>` : esc(a.place);
    return `<article class="ap${off ? " off" : ""}" data-who="${a.who}" data-uid="${a.uid}">
      <div class="apwhen">${esc(when(a))}${a.who !== me ? ` <span class="apname">${esc(a.name)}</span>` : ""}</div>
      <div class="aptitle">${off ? "Cancelled: " : ""}${esc(a.title)}</div>
      ${a.place || a.phone ? `<div class="apmeta">${where}${a.place && a.phone ? " · " : ""}${tel}</div>` : ""}
      ${a.details || a.with ? `<details class="apmore2"><summary>More</summary><div>${a.with ? "With: " + esc(a.with) + "<br>" : ""}${esc(a.details).replace(/\n/g, "<br>")}</div></details>` : ""}
      ${off ? "" : `<div class="apbtns">
        <a class="go apg" href="${esc(a.google)}" target="_blank" rel="noopener noreferrer">Add to Google</a>
        <a class="go apics" href="/api/appts/${a.who}/${a.uid}.ics" download>Add to my calendar</a>
      </div>
      <div class="apdone"${a.added ? "" : " hidden"}>✓ Added <button class="link apundo" type="button">Undo</button></div>`}
    </article>`;
  }

  function draw() {
    const rows = all.filter(a => show === "both" || a.who === show);
    list.innerHTML = rows.slice(0, limit).map(card).join("") ||
      `<p class="meta">No appointments coming up${show === "both" ? "" : " for " + (show === "mom" ? "Mom" : "Jason")}.</p>`;
    more.hidden = rows.length <= limit;
    more.textContent = `Show ${rows.length - limit} more`;
    chips.querySelectorAll("button").forEach(b => b.setAttribute("aria-pressed", String(b.dataset.show === show)));
  }

  async function mark(el, added) {
    const r = await fetch("/api/appts/added", {method: "POST", headers: H,
      body: JSON.stringify({who: el.dataset.who, uid: el.dataset.uid, added})}).catch(() => null);
    if (!r || !r.ok) return;
    const a = all.find(a => a.who === el.dataset.who && a.uid === el.dataset.uid);
    if (a) a.added = added;
    el.querySelector(".apdone").hidden = !added;
  }

  box.addEventListener("click", e => {
    const b = e.target.closest(".apg, .apics");
    if (b) { mark(b.closest(".ap"), true); return; }   // the link still opens; we just remember the tap
    if (e.target.closest(".apundo")) { mark(e.target.closest(".ap"), false); return; }
    const c = e.target.closest(".apchips button");
    if (c) { show = c.dataset.show; limit = 6; localStorage.pdApShow = show; draw(); return; }
    if (e.target === more) { limit += 10; draw(); }
  });

  fetch("/api/appts", {headers: {"X-Requested-With": "printdammit"}}).then(r => r.ok ? r.json() : null).then(d => {
    if (!d) return;
    all = d.appts; me = d.me;
    const other = me === "mom" ? "jason" : "mom";
    chips.innerHTML = `<button class="chip" type="button" data-show="${me}">Mine</button>` +
      `<button class="chip" type="button" data-show="${other}">${other === "mom" ? "Mom" : "Jason"}</button>` +
      `<button class="chip" type="button" data-show="both">Both</button>`;
    show = ["mom", "jason", "both"].includes(localStorage.pdApShow) ? localStorage.pdApShow : me;
    box.hidden = false;
    draw();
  }).catch(() => {});
})();
