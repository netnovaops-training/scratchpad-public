/* /home v2 (2026-11-24). Vanilla JS, no build step, no inline anything (strict CSP).
   Reads me.json once a minute: this person's cards in importance order (contract: generator/home_v2.py).
   Everything from the file goes in with textContent, links only if http(s) or a same-site path.
   Unknown card kinds (the Hardware card from another job, later "smart cards") render as a plain list,
   so a new kind never breaks the page. A missing number shows "—", never a fake 0.

   v2.1 (2026-11-24, Jason's phone review):
   - Bars are segmented "power" bars: they charge up to their value on the first load and then breathe gently.
     Under reduced motion they are drawn once, still.
   - A fan the generator marks "crash" (failing, or 0 rpm when it should spin) gets a small meteor on its row.
   - Metrics (zone "metrics": machines, fans, latency) are drawn at the BOTTOM, in their own section; the
     generator only sends them to people allowed to see them.
   - The event horizon is a canvas: starlight behind it bends around the hole (thin-lens equation, both images),
     small bodies spiral in. 30 fps at most, nothing drawn while the tab is hidden or the header is off screen,
     one still frame under reduced motion.
   - The city skyline (from the old wall page) is back under the horizon: it dances while the DJ is live and its
     buildings rise with the network (net.json every 5 s for people who may see metrics; nobody else gets numbers).
   - Calendar: the person's ICS link stays in THIS browser (localStorage). The page sends it to cal/events, a
     stateless proxy that fetches it and keeps nothing.

   v2.2 (2026-11-24):
   - Weather where you are: the day card asks wx (home_cal.py: DB-IP Lite city from the real client address, home for
     LAN / Tailscale / CGNAT) every 10 minutes and redraws itself with that city; me.json's home weather is the fallback.
   - Order for everyone: weather, apps, then "For you": notes/profile, shelf, the rest, photos last; metrics at the bottom.
   - New kinds: notes (open note titles + what the person filled in), shelf (newest books; decorative spines).
   - App tiles show one context line (ctx) from the app when the server has one.
   - Themes: horizon, grove, harbor, aurora, ember (same tokens and motion; the palette is the person's). */
(() => {
  "use strict";
  const EVERY = 60000, NET_EVERY = 5000, CAL_EVERY = 15 * 60000, WX_EVERY = 10 * 60000;
  const $ = (id) => document.getElementById(id);
  const DASH = "—";
  const RM = matchMedia("(prefers-reduced-motion: reduce)");
  let paused = false, timer = null, lastAt = null, lastState = "", me = null;
  /* scenes (2026-11-24): a "layout" naming a scene in SCENES sends the person to scenes/<layout>/ unless they chose
     this list view (?view=list, remembered in localStorage "home-view", shared with the scenes) or arrive with any
     ?view= (a scene sends ?view=classic when it has no seed yet, so there is never a loop). Add a scene: its folder
     under scenes/, its name here and in home_v2.py SCENES. */
  const SCENES = { space: "Space view" };
  const VIEW = new URLSearchParams(location.search).get("view");
  const VIEW_KEY = "home-view";
  if (VIEW === "list") { try { localStorage.setItem(VIEW_KEY, "list"); } catch (e) { /* private mode: fine */ } }
  function wantsList() { try { return localStorage.getItem(VIEW_KEY) === "list"; } catch (e) { return false; } }

  /* ---------- small builders ---------- */
  function el(tag, cls, text) {
    const n = document.createElement(tag);
    if (cls) n.className = cls;
    if (text !== undefined && text !== null) n.textContent = String(text);
    return n;
  }
  function icon(id, cls) {
    const ns = "http://www.w3.org/2000/svg";
    const s = document.createElementNS(ns, "svg");
    s.setAttribute("class", "i" + (cls ? " " + cls : ""));
    s.setAttribute("aria-hidden", "true");
    const u = document.createElementNS(ns, "use");
    u.setAttribute("href", "#i-" + (document.getElementById("i-" + id) ? id : "dot"));
    s.append(u);
    return s;
  }
  function safeHref(h) {
    if (typeof h !== "string" || !h) return null;
    if (h.startsWith("/") && !h.startsWith("//")) return h;
    try { const u = new URL(h); return (u.protocol === "https:" || u.protocol === "http:") ? u.href : null; }
    catch (e) { return null; }
  }
  function color(c) { return typeof c === "string" && /^#[0-9a-fA-F]{3,8}$/.test(c) ? c : null; }
  const WORD = { sun: "clear", moon: "clear", "cloud-sun": "partly cloudy", cloud: "cloudy", rain: "rain", snow: "snow",
                 fog: "fog", storm: "thunderstorm" };
  const STATES = { ok: "Online", warn: "Needs a look", bad: "Not answering", unknown: "No reading", soon: "Coming soon" };
  function dot(s) { const d = el("span", "dot"); d.dataset.s = STATES[s] ? s : "unknown"; d.setAttribute("aria-hidden", "true"); return d; }
  function val(v) { return v === null || v === undefined || v === "" ? DASH : v; }
  function clock(hhmm) {  // "16:25" -> "4:25 PM" in the visitor's own style
    if (typeof hhmm !== "string" || !/^\d\d:\d\d$/.test(hhmm)) return val(hhmm);
    const [h, m] = hhmm.split(":").map(Number), d = new Date(); d.setHours(h, m, 0, 0);
    return d.toLocaleTimeString([], { hour: "numeric", minute: m ? "2-digit" : undefined });
  }
  function ago(t) {
    if (!t) return null;
    const s = Math.max(0, Math.round(Date.now() / 1000 - t));
    if (s < 90) return "just now";
    if (s < 3600) return Math.round(s / 60) + " min ago";
    return new Date(t * 1000).toLocaleTimeString([], { hour: "numeric", minute: "2-digit" });
  }
  /* bits per second -> "1.2 Mb/s" */
  function rate(b) {
    if (typeof b !== "number") return DASH;
    for (const [n, d] of [["Gb/s", 1e9], ["Mb/s", 1e6], ["kb/s", 1e3]]) {
      if (b >= d) return (b / d).toFixed(b / d < 10 ? 1 : 0) + " " + n;
    }
    return Math.round(b) + " b/s";
  }
  /* traffic on a log scale: 1 kb/s = empty, 1 Gb/s = full (six decades; the number beside it is exact) */
  function logFrac(b) { return b > 1000 ? Math.min(1, Math.log10(b / 1000) / 6) : 0; }

  /* ---------- power bars (v2.1) ----------
     A track of 12 cells (a CSS mask), an optional shaded band (the normal range) and a fill scaled to the value.
     Colour = the row's status; the number and word beside it say the same in text. --i staggers the breathing. */
  let barN = 0;
  function powerBar(frac, s, band) {
    const tr = el("span", "track pw"); tr.setAttribute("aria-hidden", "true"); tr.dataset.s = s;
    if (band) {
      const b = el("span", "band");
      b.style.setProperty("--lo", band[0] + "%"); b.style.setProperty("--hi", band[1] + "%");
      tr.append(b);
    }
    const f = el("span", "fill");
    const v = typeof frac === "number" && isFinite(frac) ? Math.min(1, Math.max(0, frac)) : 0;
    f.style.setProperty("--f", v.toFixed(3));
    f.style.setProperty("--i", String(barN++ % 9));
    tr.append(f);
    return tr;
  }

  /* ---------- the card frame ---------- */
  const HW_PILL = { ok: "All normal", warn: "Check", bad: "Alert", unknown: "No reading", soon: "Coming soon" };
  const LAT_PILL = { ok: "All direct", warn: "A slow path", bad: "No answer", unknown: "Not measured", soon: "Coming soon" };
  const PILL = { fans: HW_PILL, hardware: HW_PILL, latency: LAT_PILL };   // hardware is never "not answering"
  function frame(c, tag) {
    const card = el(tag || "article", "card");
    card.dataset.kind = String(c.kind || "list");
    card.dataset.s = STATES[c.status] ? c.status : "unknown";
    if (c.size === "wide" || c.size === "tall") card.dataset.size = c.size;
    if (typeof c.theme_hint === "string") card.dataset.skin = c.theme_hint;
    const acc = color(c.accent); if (acc) card.style.setProperty("--c", acc);
    const h = el("div", "card-h");
    const g = el("span", "glyph"); g.append(icon(c.icon || "dot")); h.append(g);
    const h3 = el("h3", null, val(c.title)); const hid = "c-" + String(c.id || Math.random()).replace(/[^\w-]/g, "");
    h3.id = hid; card.setAttribute("aria-labelledby", hid); h.append(h3);
    const words = PILL[c.kind] || STATES;   // hardware is never "not answering"
    const p = el("span", "pill"); p.append(dot(c.status), el("span", null, words[c.status] || words.unknown));
    // a status pill only where status is the news: machines, hardware, services, placeholders, unknown kinds
    const pillKinds = ["machine", "fans", "latency", "novashare", "abyss", "photos"];
    if (!["day", "calendar", "notes", "shelf"].includes(c.kind) && (pillKinds.includes(c.kind) || !KIND[c.kind] || c.status !== "ok")) h.append(p);
    card.append(h);
    if (c.line && c.kind !== "calendar") card.append(el("p", "line", c.line));
    return card;
  }
  function figs(items) {
    const dl = el("dl", "figs");
    (items || []).forEach((it) => {
      const d = el("div"); d.append(el("dt", null, val(it.label)));
      const has = it.value !== null && it.value !== undefined && it.value !== "";
      const deg = has && typeof it.unit === "string" && it.unit.startsWith("°");  // 44° reads as one number
      const dd = el("dd", null, deg ? it.value + it.unit : val(it.value));
      if (it.unit && has && !deg) dd.append(el("small", null, String(it.unit).trim()));
      if (it.detail) dd.append(el("span", "note", it.detail));
      d.append(dd); dl.append(d);
    });
    return dl;
  }
  /* Fans & temps rows (2026-11-24): label, number, status word (dot shape + word, never colour alone), then a
     power bar. The bar's colour is the generator's status (hw_watch.py's alert rules); its shaded band is the
     normal range. "off" = nothing plugged into that header (grey, no fill). v2.1: "crash" adds the meteor. */
  const HW_S = ["ok", "warn", "bad", "off", "unknown"];
  function hwNum(it) {
    if (typeof it.value !== "number") return DASH;
    if (it.unit === "rpm") return it.value.toLocaleString() + " rpm";
    if (it.unit === "°C") return it.value + " °C";
    return String(it.value) + (it.unit ? " " + it.unit : "");
  }
  function pct(v, lo, hi) { return Math.min(100, Math.max(0, ((v - lo) / (hi - lo)) * 100)); }
  function meteor() {
    const m = el("span", "meteor"); m.setAttribute("aria-hidden", "true");
    m.append(el("i", "streak"), el("i", "hit"));
    return m;
  }
  function hwRow(it) {
    const s = HW_S.includes(it.status) ? it.status : "unknown";
    const li = el("li", "hw-r"); li.dataset.s = s;
    const d = el("span", "dot"); d.dataset.s = s; d.setAttribute("aria-hidden", "true");
    const w = el("span", "hw-w"); w.append(d, el("span", null, val(it.word)));
    const num = it.unit ? hwNum(it) : "";   // no unit = a status-only row (NAS pool, volume): no number, no dash
    li.append(el("span", "hw-l", val(it.label)), el("span", "vh", ": "), el("span", "hw-v", num),
              el("span", "vh", num ? ", " : ""), w);
    if (typeof it.min === "number" && typeof it.max === "number" && it.max > it.min) {
      const band = typeof it.hi === "number" ? [pct(typeof it.lo === "number" ? it.lo : it.min, it.min, it.max), pct(it.hi, it.min, it.max)] : null;
      const frac = typeof it.value === "number" && s !== "off" ? pct(it.value, it.min, it.max) / 100 : 0;
      li.append(powerBar(frac, s, band));
    }
    if (it.crash) { li.classList.add("crash"); li.append(meteor()); }
    if (it.detail) li.append(el("span", "hw-d", it.detail));
    return li;
  }

  function more(card, c, words) {
    const href = safeHref(c.href || (c.actions && c.actions[0] && c.actions[0].href));
    if (!href) return;
    const a = el("a", "more", words || (c.actions && c.actions[0] && c.actions[0].label) || "Open " + c.title);
    a.href = href; card.append(a);
  }
  function stamp(card, c) {
    const w = ago(c.updated);
    if (w && Date.now() / 1000 - c.updated > 300) card.append(el("p", "stamp", "As of " + w));
  }

  /* ---------- calendar (v2.1): the link never leaves this browser except to the stateless proxy ---------- */
  const CAL_HOSTS = /^(calendar\.proton\.me|calendar\.google\.com|p\d{1,3}-caldav\.icloud\.com)$/i;
  const cal = { node: null, events: null, error: "", at: 0, busy: false };
  const calKey = () => "home.cal." + String((me && me.who) || "me");
  function calGet() { try { return localStorage.getItem(calKey()) || ""; } catch (e) { return ""; } }
  function calSet(v) {
    try { if (v) localStorage.setItem(calKey(), v); else localStorage.removeItem(calKey()); return true; }
    catch (e) { return false; }
  }
  function calCheck(raw) {
    let u;
    try { u = new URL(String(raw).trim().replace(/^webcal:\/\//i, "https://")); } catch (e) { return "Paste the whole link, starting with https://"; }
    if (u.protocol !== "https:") return "Use the calendar's https sharing link.";
    if (!CAL_HOSTS.test(u.hostname)) return "Only Proton, Google and Apple calendar links work here.";
    return "";
  }
  async function calFetch(url) {
    const r = await fetch("cal/events", {
      method: "POST", cache: "no-store", credentials: "same-origin",
      headers: { "Content-Type": "application/json", "X-Home": "1" },
      body: JSON.stringify({ url, tz: Intl.DateTimeFormat().resolvedOptions().timeZone || "" }),
    });
    let d = {};
    try { d = await r.json(); } catch (e) { /* a proxy error page: keep the plain words below */ }
    if (!r.ok) throw new Error(typeof d.error === "string" ? d.error : "Could not read that calendar. Try again later.");
    return d;
  }
  async function calRefresh(force) {
    const url = calGet();
    if (!url || cal.busy || (!force && Date.now() - cal.at < CAL_EVERY)) return;
    cal.busy = true;
    try { const d = await calFetch(url); cal.events = Array.isArray(d.events) ? d.events : []; cal.error = ""; }
    catch (e) { cal.error = e.message; }
    cal.busy = false; cal.at = Date.now();
    calDraw();
  }
  function dayWord(d) {
    const t = new Date(); t.setHours(0, 0, 0, 0);
    const n = Math.round((new Date(d.getFullYear(), d.getMonth(), d.getDate()) - t) / 86400000);
    return n === 0 ? "Today" : n === 1 ? "Tomorrow" : d.toLocaleDateString([], { weekday: "long", month: "short", day: "numeric" });
  }
  function calDraw() {
    const card = cal.node; if (!card) return;
    const body = card.querySelector(".cal-body"), pill = card.querySelector(".pill");
    const url = calGet();
    body.replaceChildren();
    pill.replaceChildren(dot(url ? (cal.error ? "warn" : "ok") : "unknown"),
                         el("span", null, url ? (cal.error ? "Can't read it" : "Connected") : "Not connected"));
    if (!url) { body.append(el("p", "line", "Connect your calendar to see today's events."), calForm()); return; }
    if (cal.error) body.append(el("p", "cal-err", cal.error));
    if (cal.events === null) { body.append(el("p", "line", cal.busy ? "Reading your calendar…" : "Not read yet.")); }
    else if (!cal.events.length) { body.append(el("p", "line", "Nothing on your calendar for the next 7 days.")); }
    else if (!cal.events.some((e) => { const d = e.allDay ? new Date(e.start + "T00:00:00") : new Date(e.start); const x = new Date(); x.setHours(0, 0, 0, 0); x.setDate(x.getDate() + 3); return d < x; })) {
      body.append(el("p", "line", "Nothing in the next 3 days.")); }
    else {
      // 12-17 (Jason): the next three days, up to 4 events each (was the first 10 events, so a busy today hid the rest)
      const groups = [], by = {}, more = {}, t0 = new Date(); t0.setHours(0, 0, 0, 0);
      const end = new Date(t0); end.setDate(end.getDate() + 3);
      cal.events.forEach((e) => {
        const start = e.allDay ? new Date(e.start + "T00:00:00") : new Date(e.start);
        if (isNaN(start) || start >= end) return;
        const k = dayWord(start);
        if (by[k] && by[k].length >= 4) { more[k] = (more[k] || 0) + 1; return; }
        if (!by[k]) { by[k] = []; groups.push(k); }
        by[k].push([e, start]);
      });
      groups.forEach((k) => {
        const sec = el("div", "cal-day"); const h = el("h4", null, k);   // not a landmark: "Today" would clash with the section
        const ul = el("ul", "cal-ev");
        by[k].forEach(([e, start]) => {
          const li = el("li");
          li.append(el("span", "when", e.allDay ? "All day" : start.toLocaleTimeString([], { hour: "numeric", minute: "2-digit" })),
                    el("span", "what", val(e.title)));
          if (e.where) li.append(el("span", "where", e.where));
          ul.append(li);
        });
        if (more[k]) ul.append(el("li", "cal-more", "+" + more[k] + " more"));
        sec.append(h, ul); body.append(sec);
      });
    }
    const foot = el("div", "cal-foot");
    foot.append(el("span", null, cal.at ? "Checked " + ago(Math.round(cal.at / 1000)) : ""));
    const off = el("button", "linkish", "Disconnect"); off.type = "button";
    off.addEventListener("click", () => { calSet(""); cal.events = null; cal.error = ""; cal.at = 0; calDraw();
      const f = card.querySelector("input"); if (f) f.focus(); });
    foot.append(off); body.append(foot);
  }
  function calForm() {
    const f = el("form", "cal-form"); f.noValidate = true;
    const lab = el("label", null, "Calendar link (ICS)"); lab.htmlFor = "cal-url";
    const inp = el("input"); inp.id = "cal-url"; inp.type = "url"; inp.inputMode = "url"; inp.autocomplete = "off";
    inp.spellcheck = false; inp.required = true; inp.setAttribute("aria-describedby", "cal-how cal-priv");
    const how = el("p", "hint", "Proton: Settings > Calendars > Share > Share with anyone, copy the link. Google: calendar "
      + "settings > Secret address in iCal format. Apple: share as Public, copy the link.");
    how.id = "cal-how";
    const err = el("p", "cal-err"); err.id = "cal-err"; err.hidden = true;
    const btn = el("button", "btn", "Connect calendar"); btn.type = "submit";
    // Audit 2026-11-24 #18: the link is a secret (anyone holding it reads the calendar) and sits in localStorage,
    // which this page's own scripts can read; accepted under the CSP script-src 'self', and said plainly here.
    const priv = el("p", "hint", "The link stays in this browser. The server fetches your events on each visit and keeps "
      + "nothing. Anyone with the link can read the calendar, so use Disconnect on a shared computer.");
    priv.id = "cal-priv";
    f.append(lab, inp, how, err, btn, priv);
    f.addEventListener("submit", async (ev) => {
      ev.preventDefault();
      const raw = inp.value.trim(), why = calCheck(raw);
      const fail = (t) => { err.textContent = t; err.hidden = false; inp.setAttribute("aria-invalid", "true");
        inp.setAttribute("aria-describedby", "cal-err cal-how cal-priv"); inp.focus(); };
      if (why) return fail(why);
      btn.disabled = true; btn.textContent = "Connecting…";
      try {
        const d = await calFetch(raw);
        if (!calSet(raw)) return fail("This browser won't keep the link (private window?). Try a normal window.");
        cal.events = Array.isArray(d.events) ? d.events : []; cal.error = ""; cal.at = Date.now();
        calDraw();
        const h = cal.node.querySelector("h3"); if (h) { h.tabIndex = -1; h.focus(); }
      } catch (e) { fail(e.message); }
      finally { btn.disabled = false; btn.textContent = "Connect calendar"; }
    });
    return f;
  }

  /* ---------- one renderer per kind; anything else is a list ---------- */
  const KIND = {
    day(c) {
      const card = frame(c);
      // v2.2: say whose weather this is; the generator's card is always home, wx may be the visitor's own city
      const where = el("p", "where", c.home === false ? "Weather where you are" : "Weather at home");
      if (c.now) card.querySelector(".card-h").after(where);   // 12-09: without a forecast the line below says it once
      const hr = new Date().getHours();
      // the sky tint follows the visitor's hour: dawn and dusk warm, night cool
      const sky = hr < 6 || hr >= 20 ? "#7f8cff" : hr < 9 || hr >= 17 ? "#ff9a5a" : "#ffc46b";
      card.style.setProperty("--sky", sky);
      if (c.now) {
        const wx = el("div", "wx");
        const big = el("p", "now", (c.now.temp ?? DASH) + "°");
        const right = el("div");
        const w = el("p", "word"); w.append(icon(c.icon || "cloud", "big"));
        right.append(w, el("p", "word", val(c.now.word)), el("p", "feels", "Feels like " + val(c.now.feels) + "°"));
        wx.append(big, right); card.append(wx);
      } else if (c.wait) {
        card.append(el("p", "line", "Finding the weather where you are…"));
      } else if (c.ask) {
        card.append(el("p", "line", "Allow location for local weather."));
      } else {
        card.append(el("p", "line", "The forecast is not available right now."));
      }
      if (c.ask || c.askable || c.saved) {   // 12-09: the browser's location prompt only ever follows a tap
        const row = el("p", "line");
        if (c.saved) row.append("Using your saved location. ");
        if (c.ask || c.askable) {
          const b = el("button", c.ask ? "btn" : "linkish", "Locate me"); b.type = "button";
          b.addEventListener("click", () => { b.disabled = true; wxRefresh(true, true); });
          row.append(b);
        }
        if (c.saved) {
          const f = el("button", "linkish", "Forget"); f.type = "button";
          f.addEventListener("click", () => { wxSave(null); wx.data = null; wxRefresh(true); });
          row.append(" ", f);
        }
        card.append(row);
      }
      if (Array.isArray(c.hours) && c.hours.length) {
        const ul = el("ul", "hours"); ul.setAttribute("aria-label", "Next hours");
        c.hours.slice(0, 6).forEach((h) => {
          const li = el("li"); li.append(el("span", null, clock(h.t)), icon(h.icon || "cloud"), el("span", "vh", WORD[h.icon] || ""),
                    el("b", null, val(h.temp) + "°"));
          ul.append(li);
        });
        card.append(ul);
      }
      if (c.items && c.items.length) {
        card.append(figs(c.items.map((it) => {
          if (it.label !== "Sunset") return it;
          const t = clock(it.value), m = /^(.*?)\s*([AaPp]\.?\s?[Mm]\.?)$/.exec(t);  // "4:25 PM": the PM goes small
          return m ? { ...it, value: m[1], unit: m[2] } : { ...it, value: t };
        })));
      }
      return card;
    },
    todo(c) {
      const card = frame(c);
      if (c.items && c.items.length) {
        const ul = el("ul", "todo");
        c.items.forEach((it) => {
          const li = el("li"), a = el("a"); const h = safeHref(it.href) || "/tickets/"; a.href = h;
          const tn = el("span", "tn", it.label);
          if (it.status) tn.append(el("small", null, it.status));   // 12-09: In progress / Closing / Next
          a.append(tn, el("span", "tt", val(it.detail))); li.append(a); ul.append(li);
        });
        card.append(ul);
      } else {
        card.append(el("p", "line", "Nothing pinned right now."));
      }
      more(card, c); return card;
    },
    machine(c) {
      const card = frame(c);
      const ul = el("ul", "meters");
      (c.items || []).forEach((it) => {
        const s = STATES[it.status] ? it.status : "unknown";
        const li = el("li"); li.dataset.s = s;
        const bw = it.unit === "b/s", num = typeof it.value === "number";
        const v = !num ? DASH : bw ? rate(it.value) : it.value + (it.unit || "");
        li.append(el("span", null, it.label), el("span", "v", v));
        const frac = !num ? null : bw ? logFrac(it.value) : (it.unit === "%" || it.unit === "°C") ? it.value / 100 : null;
        if (bw) li.classList.add("bw");
        li.append(powerBar(frac, s)); ul.append(li);
      });
      card.append(ul); stamp(card, c); more(card, c, "Open the Engine Bay"); return card;
    },
    fans(c) {  // Fans & temps: grouped rows (fans, temperatures, drives, NAS), flowing into columns when wide
      const card = frame(c);
      const groups = [], by = {};
      (c.items || []).forEach((it) => { const g = it.group || ""; if (!by[g]) { by[g] = []; groups.push(g); } by[g].push(it); });
      if (groups.length) {
        const wrap = el("div", "hw");
        groups.forEach((g, gi) => {
          const sec = el("section", "hw-g");
          if (g) { const h = el("h4", null, g); h.id = "hwg-" + gi; sec.setAttribute("aria-labelledby", h.id); sec.append(h); }
          const ul = el("ul", "hw-rows"); by[g].forEach((it) => ul.append(hwRow(it)));
          sec.append(ul); wrap.append(sec);
        });
        card.append(wrap);
      }
      stamp(card, c); more(card, c, "Open the hardware dashboard"); return card;
    },
    latency(c) {  // one slim row: NUC to each machine, number + word + dot shape
      const card = frame(c);
      const ul = el("ul", "lat");
      (c.items || []).forEach((it) => {
        const s = STATES[it.status] ? it.status : "unknown";
        const li = el("li"); li.dataset.s = s;
        const v = typeof it.value === "number" ? it.value.toLocaleString([], { maximumFractionDigits: 1 }) + " ms" : DASH;
        const w = el("span", "lat-w"); w.append(dot(s), el("span", null, val(it.word)));
        li.append(el("span", "lat-l", "NUC to " + val(it.label)), el("span", "vh", ": "), el("span", "lat-v", v),
                  el("span", "vh", ", "), w);
        ul.append(li);
      });
      card.append(ul); stamp(card, c); return card;
    },
    photos(c) {
      const card = frame(c);
      const s = el("div", "soon"); s.setAttribute("aria-hidden", "true");
      for (let i = 0; i < 3; i++) s.append(el("span"));
      card.append(s); return card;
    },
    calendar(c) {
      if (cal.node) return cal.node;            // one live node: a half-typed link survives the minute refresh
      const card = frame(c);
      const p = el("span", "pill"); card.querySelector(".card-h").append(p);
      card.append(el("div", "cal-body"));
      cal.node = card; calDraw(); calRefresh(false);
      return card;
    },
    notes(c) {   // v2.2: what the person wrote and filled in, read-only; the page itself is where they edit
      const card = frame(c);
      if (c.items && c.items.length) {
        const ul = el("ul", "notes");
        c.items.forEach((it) => {
          const li = el("li"), h = safeHref(it.href), a = el(h ? "a" : "span", "note-t");
          if (h) a.href = h;
          a.append(el("span", "nt", val(it.label)));
          if (it.detail) {
            const d = new Date(it.detail + "T12:00:00");
            a.append(el("span", "nd", isNaN(d) ? it.detail : "Updated " + d.toLocaleDateString([], { month: "short", day: "numeric" })));
          }
          li.append(a); ul.append(li);
        });
        card.append(ul);
      }
      if (Array.isArray(c.profile) && c.profile.length) {
        const dl = el("dl", "profile");
        c.profile.forEach((it) => { const d = el("div"); d.append(el("dt", null, val(it.label)), el("dd", null, val(it.value))); dl.append(d); });
        card.append(dl);
      }
      more(card, c, "Open your page"); return card;
    },
    shelf(c) {   // v2.2: newest books; the spines are decoration (their heights come from the title), the list is the content
      const card = frame(c);
      const books = (c.items || []).slice(0, 6);
      if (books.length) {
        const row = el("div", "spines"); row.setAttribute("aria-hidden", "true");
        books.forEach((b, i) => {
          let hsh = 0; for (const ch of String(b.label || "")) hsh = (hsh * 31 + ch.charCodeAt(0)) >>> 0;
          const sp = el("span"); sp.style.setProperty("--h", (62 + (hsh % 38)) + "%"); sp.dataset.k = String(i % 3); row.append(sp);
        });
        const ul = el("ul", "books");
        books.forEach((b) => {
          const li = el("li"); li.append(el("span", "bt", val(b.label)));
          if (typeof b.at === "number") li.append(el("span", "bd", "Added " + new Date(b.at * 1000).toLocaleDateString([], { month: "short", day: "numeric" })));
          ul.append(li);
        });
        card.append(row, ul);
      } else {
        card.append(el("p", "line", "No books on this shelf yet."));
      }
      more(card, c); return card;
    },
    abyss(c) { const card = frame(c); card.append(figs(c.items)); stamp(card, c); more(card, c, "Open Abyss"); return card; },
    novashare(c) { const card = frame(c); card.append(figs(c.items)); more(card, c, "Open Novashare"); return card; },
    list(c) {  // generic: Hardware and any future kind
      const card = frame(c);
      if (c.items && c.items.length) card.append(figs(c.items));
      stamp(card, c); more(card, c); return card;
    },
  };

  /* ---------- apps ---------- */
  /* 12-09 H8: a tile's picture loads only when the tile is within 300 px of the screen. The picture is made in code
     and joins the page on load, so loading="lazy" would do nothing. One shared watcher; no watcher = load now.
     OUTCOME 12-09: see scratchpad home-h8/report.html (first load and scroll counts, phone + desktop). */
  let artIO = null; const artLoad = new WeakMap();
  function artWhenNear(node, load) {
    if (!("IntersectionObserver" in window)) { load(); return; }
    artIO = artIO || new IntersectionObserver((es) => es.forEach((e) => {
      if (!e.isIntersecting) return;
      artIO.unobserve(e.target); const f = artLoad.get(e.target); artLoad.delete(e.target); if (f) f();
    }), { rootMargin: "300px 0px" });
    artLoad.set(node, load); artIO.observe(node);
  }
  // 12-17: a tile's log fades at the bottom only when it has more than fits (3 lines at most)
  function fadeLogs() { requestAnimationFrame(() => document.querySelectorAll(".app .log").forEach((x) =>
    x.classList.toggle("more", x.scrollHeight > x.clientHeight + 1))); }
  addEventListener("resize", () => { clearTimeout(fadeLogs.t); fadeLogs.t = setTimeout(fadeLogs, 200); });
  function appTile(c) {
    const li = el("li");
    const a = el("a", "app"); const h = safeHref(c.href); if (h) a.href = h;
    a.dataset.s = STATES[c.status] ? c.status : "unknown";
    if (typeof c.theme_hint === "string") a.dataset.skin = c.theme_hint;
    const acc = color(c.accent); if (acc) a.style.setProperty("--c", acc);
    { let h = 7; for (const ch of String(c.title || "")) h = (h * 31 + ch.charCodeAt(0)) >>> 0;   // 12-09 stars: own breath
      li.style.setProperty("--bd", (5 + (h % 40) / 10).toFixed(1) + "s"); li.style.setProperty("--bp", "-" + ((h >> 8) % 70) / 10 + "s"); }
    if (c.title === "Your page") a.classList.add("big");
    const g = el("span", "glyph"); g.append(icon(c.icon || "dot"));
    if (typeof c.art === "string" && /^icons\/[a-z-]+\.webp$/.test(c.art)) {   // 12-08: the card's picture; sprite stays if it fails
      const im = new Image(96, 96); im.alt = ""; im.decoding = "async";
      artWhenNear(a, () => { im.src = c.art + "?v=c1"; });   // 12-08 cadet set: new files, same names; ?v makes phones fetch them
      im.onload = () => { g.replaceChildren(im); g.classList.add("art");
        a.style.setProperty("--art", `url("${im.src}")`); a.dataset.art = "1"; };   // 12-09: the picture, faded, behind the tile
      im.onerror = () => { const calm = c.art.replace(/-(action|drama|celebration|busy|frantic)\.webp$/, ".webp");   // 12-08 moods
        if (calm !== c.art && !im.dataset.calm) { im.dataset.calm = "1"; im.src = calm + "?v=c1"; } };
    }
    const detail = (c.items && c.items[0] && c.items[0].detail) || STATES[c.status] || STATES.unknown;
    const s = el("span", "s"); s.append(dot(c.status), el("span", null, detail));
    const MOODW = { calm: "Calm", action: "Action", drama: "Drama", celebration: "Celebrating", busy: "Busy", frantic: "Frantic" };
    if (MOODW[c.mood]) { const m = el("span", "mood", MOODW[c.mood]); m.dataset.m = c.mood; s.append(m); }   // 12-08: the mood in words
    const name = el("b", null, val(c.title)); name.translate = false;  // app names are brand names
    // 12-17 square tile: logo beside the name, the number (if the app reports one), the log, then the status
    const head = el("span", "th"); head.append(g, name); a.append(head);
    const n = c.stat && Number.isFinite(c.stat.n) ? c.stat : null;
    if (n) { const r = el("span", "num"); r.append(el("strong", null, n.n.toLocaleString()), el("span", null, val(n.label || ""))); a.append(r); }
    const lines = (Array.isArray(c.log) ? c.log.filter((x) => typeof x === "string" && x) : []).slice(0, 6);
    if (!lines.length && typeof c.ctx === "string" && c.ctx) lines.push(c.ctx);   // v2.2: one line from the app itself
    const log = el("span", lines.length ? "log" : "log l");                        // nothing from the app: its description
    (lines.length ? lines : [c.line || ""]).forEach((t) => log.append(el("span", null, t)));
    a.append(log, s);
    li.append(a);
    // 12-17: on Android a card with an app link opens the phone app (Chrome falls back to the website if the app
    // is missing); a small "Website" link stays under it. Only intent:// links of this exact shape are used.
    if (/Android/i.test(navigator.userAgent) && typeof c.app_href === "string" &&
        /^intent:\/\/[\w.\/-]*#Intent;[\w.;=%-]+;end$/.test(c.app_href) && h) {
      a.href = c.app_href; a.dataset.appLink = "1";
      const w = el("a", "alt", "Website"); w.href = h; li.append(w);
    }
    return li;
  }

  /* ---------- the city (v2.1): back from the old wall, in this theme ----------
     40 buildings (24 on a phone) with seeded shapes, drawn on a canvas. Height = its base x the network level (the
     machines' traffic against their own busiest moment in the last 2 minutes, like the old page); a new level eases in
     over about a second. While the DJ is live every other building bounces to its own beat and the windows turn
     party-coloured. It is drawn on the horizon's ticker (20 fps) and ONLY while something moves; a still city costs
     nothing. Measured 2026-11-24 in a real Edge window: 20 CSS-animated DOM buildings + the horizon = 19-38% of a core,
     because they forced 60 fps frames and repaints; this way the whole page stays near the cost of one 20 fps canvas. */
  const city = { live: false, bps: null, peak: [], net: false, netTimer: null, base: [], cur: [], want: [],
                 cv: $("city"), g: null, W: 0, H: 0, dpr: 1, spr: null, party: null, dirty: true };
  function citySprites() {   // one tall building per slot, painted once (body, lit top edge, a grid of windows)
    const c = city, cs = getComputedStyle(document.documentElement), v = (n, f) => cs.getPropertyValue(n).trim() || f;
    const light = matchMedia("(prefers-color-scheme: light-off)").matches;
    const body = light ? hexA(v("--ring-b", "#9b6cf0"), .3) : v("--surface-2", "#1a1430");
    const foot = light ? hexA(v("--ring-b", "#9b6cf0"), .12) : v("--bg-2", "#0e0a1a");
    const edge = hexA(v("--ring-b", "#b388ff"), .45), win = v("--flare", "#ff8a3d"), win2 = v("--accent", "#b388ff");
    const n = c.base.length, gap = 3 * c.dpr, pad = Math.round(c.W * .02);
    c.bw = Math.max(2, (c.W - 2 * pad - gap * (n - 1)) / n); c.pad = pad; c.gap = gap;
    const make = (wc) => {
      const s = document.createElement("canvas"); s.width = Math.ceil(c.bw); s.height = c.H;
      const g = s.getContext("2d"), grd = g.createLinearGradient(0, 0, 0, c.H);
      grd.addColorStop(0, body); grd.addColorStop(1, foot);
      g.fillStyle = grd; g.fillRect(0, 0, s.width, c.H);
      g.fillStyle = edge; g.fillRect(0, 0, s.width, Math.max(1, c.dpr));
      g.fillStyle = hexA(wc, light ? .55 : .75);
      const step = 5 * c.dpr, row = 6 * c.dpr, d = Math.max(1, 1.6 * c.dpr);
      for (let y = 5 * c.dpr; y < c.H; y += row) for (let x = 2 * c.dpr; x < s.width - d; x += step) g.fillRect(x, y, d, d);
      return s;
    };
    c.spr = make(win); c.party = make(win2);
  }
  function citySize() {
    const c = city; if (!c.g) return;
    const r = c.cv.getBoundingClientRect(); if (!r.width) return;
    c.dpr = Math.min(1.5, window.devicePixelRatio || 1);
    c.W = Math.round(r.width * c.dpr); c.H = Math.round(r.height * c.dpr); c.cv.width = c.W; c.cv.height = c.H;
    const n = r.width < 640 ? 24 : 40;
    if (c.base.length !== n) {
      let seed = 1979; const rnd = () => ((seed = (seed * 16807) % 2147483647) / 2147483647);
      c.base = []; for (let i = 0; i < n; i++) {
        c.base.push({ shape: .3 + rnd() * .7 * (1 - Math.abs(i - n / 2) / (n * .85)), react: .35 + rnd() * .65,
                      beat: .42 + rnd() * .5, ph: rnd(), spire: rnd() < .22, dance: i % 2 === 0 });
      }
      c.cur = c.base.map(() => .3); c.want = c.cur.slice();
    }
    citySprites(); c.dirty = true; cityTarget(); cityFrame(performance.now(), true);
  }
  function cityTarget() {
    let level = .4;                                   // no numbers (family, guests): a calm, half-lit city
    if (typeof city.bps === "number") {
      city.peak.push(city.bps); if (city.peak.length > 24) city.peak.shift();
      level = .25 + .75 * Math.sqrt(Math.min(1, city.bps / Math.max(1, ...city.peak)));
    }
    city.want = city.base.map((b) => Math.min(1, b.shape * (1 - b.react + b.react * level)));
    if (RM.matches) city.cur = city.want.slice();     // reduced motion: the new heights, at once, no easing
    city.dirty = true;
  }
  /* Called by the horizon's ticker, and once after any change. Draws only when something moved. */
  function cityFrame(now, force) {
    const c = city; if (!c.g || !c.spr) return;
    let moving = false;
    c.cur = c.cur.map((h, i) => { const w = c.want[i]; if (Math.abs(w - h) < .002) return w; moving = true; return h + (w - h) * .18; });
    const dancing = c.live && !RM.matches;
    if (!force && !moving && !dancing && !c.dirty) return;
    c.dirty = false;
    const g = c.g; g.clearRect(0, 0, c.W, c.H);
    const img = c.live ? c.party : c.spr;
    c.base.forEach((b, i) => {
      let h = c.cur[i] * c.H;
      if (dancing && b.dance) h *= 1 + .14 * (.5 - .5 * Math.cos(2 * Math.PI * (now / 1000 / b.beat + b.ph)));
      h = Math.max(2, Math.min(c.H, Math.round(h)));
      const x = Math.round(c.pad + i * (c.bw + c.gap)), w = Math.ceil(c.bw);
      g.drawImage(img, 0, 0, w, h, x, c.H - h, w, h);
      if (b.spire) { g.clearRect(x, c.H - h, 1 * c.dpr, 2 * c.dpr); g.clearRect(x + w - c.dpr, c.H - h, c.dpr, 2 * c.dpr); }
    });
  }
  function cityDraw() {          // new data (live state, traffic): new targets; the ticker eases them in
    $("dj").hidden = !city.live;
    if (!city.g && city.cv && city.cv.getContext) {
      city.g = city.cv.getContext("2d");
      if (city.g) {
        new ResizeObserver(citySize).observe(city.cv);
        matchMedia("(prefers-color-scheme: light-off)").addEventListener("change", () => { citySprites(); city.dirty = true; cityFrame(performance.now(), true); });
      }
    }
    cityTarget();
    if (!lens.running()) { city.cur = city.want.slice(); cityFrame(performance.now(), true); }   // no ticker: jump, draw once
  }
  async function cityNet() {
    if (paused || document.hidden || !city.net) return;
    try {
      const r = await fetch("net.json", { cache: "no-store", credentials: "same-origin" });
      if (r.status === 403 || r.status === 404) { city.net = false; clearInterval(city.netTimer); return; }  // not allowed: the minute number is enough
      if (!r.ok) return;
      const d = await r.json();
      if (Date.now() / 1000 - d.at > 30) return;
      let sum = 0, known = 0;
      Object.values(d.machines || {}).forEach((m) => { ["down", "upl"].forEach((k) => { if (typeof m[k] === "number") { sum += m[k]; known++; } }); });
      if (known) { city.bps = sum; cityDraw(); }
    } catch (e) { /* keep the last height */ }
  }

  /* ---------- the event horizon (v2.1): a canvas that bends the light behind it ----------
     Thin-lens point mass: a star at distance b from the hole shows at (b ± sqrt(b² + 4E²)) / 2 along the same line,
     brightened by (u² + 2) / (u·sqrt(u² + 4)) ± 1, u = b / E, and stretched along the ring. The disk, its lensed far
     side over the top, the shadow and the photon ring are painted once into a sprite (again only when the size or
     colours change) and put on a second, still canvas above this one. Per frame: ~170 stars and 16 small bodies spiralling
     in, nothing else. */
  function hexA(h, a) {
    const m = /^#([0-9a-f]{3}|[0-9a-f]{6})$/i.exec(String(h).trim());
    if (!m) return h;
    let x = m[1]; if (x.length === 3) x = x.replace(/./g, "$&$&");
    const n = parseInt(x, 16);
    return `rgba(${n >> 16},${(n >> 8) & 255},${n & 255},${a})`;
  }
  const lens = (() => {
    const cv = $("lens");
    const none = { colors() {}, wake() {}, running: () => false };
    if (!cv || !cv.getContext) return none;
    const ctx = cv.getContext("2d"), hole = $("lens-hole"), hg = hole && hole.getContext("2d");
    if (!ctx || !hg) return none;
    document.documentElement.classList.add("lensing");
    let W = 1, H = 1, dpr = 1, cx = 0, cy = 0, R = 10, E = 20, TILT = -0.14, FLAT = .26;
    let stars = [], motes = [], spr = null, sw = 0, col = null, raf = 0, lastDraw = 0, lastT = 0, onscreen = true;
    let seed = 4242;
    const rnd = () => ((seed = (seed * 16807) % 2147483647) / 2147483647);
    cv._frames = 0;
    function colors() {
      const cs = getComputedStyle(document.documentElement), g = (n, f) => cs.getPropertyValue(n).trim() || f;
      col = { a: g("--ring-a", "#ff8a3d"), b: g("--ring-b", "#b388ff"), bg: g("--bg", "#07050d"), ink: g("--ink", "#f1ecff"),
              light: matchMedia("(prefers-color-scheme: light-off)").matches };
      if (W > 1 && stars.length) { sprite(); if (!running()) draw(performance.now()); }
    }
    function spawn(anywhere) {
      return { r: R * (anywhere ? 1.5 + rnd() * 3.4 : 4.2 + rnd() * 1.4), th: rnd() * Math.PI * 2, w: .6 + rnd() * .7, c: rnd() < .65 ? 0 : 1 };
    }
    function setup() {
      const r = cv.getBoundingClientRect();
      if (!r.width || !r.height) return;
      dpr = Math.min(1.5, window.devicePixelRatio || 1);
      W = Math.max(1, Math.round(r.width * dpr)); H = Math.max(1, Math.round(r.height * dpr));
      cv.width = W; cv.height = H;
      const phone = r.width < 640;
      R = Math.max(6, Math.round((phone ? Math.min(r.width * .085, 34) : Math.min(r.height * .17, 70)) * dpr));
      cx = Math.round(W * (phone ? .86 : .56)); cy = Math.round(H * (phone ? .2 : .3)); E = R * 1.9;   // desktop: the canvas is the right 36rem
      seed = 4242; stars = [];
      const n = Math.min(170, Math.round(r.width * r.height / 1900));
      for (let i = 0; i < n; i++) stars.push({ x: rnd() * W, y: rnd() * H, s: (.5 + rnd() * 1.1) * dpr, a: .25 + rnd() * .6, v: (.5 + rnd() * 1.3) * dpr });
      motes = []; for (let i = 0; i < 16; i++) motes.push(spawn(true));
      if (!col) colors(); sprite();
      draw(performance.now());
    }
    function ring(g, from, to) {   // the flattened accretion disk, drawn in the tilted, squashed frame
      const grd = g.createLinearGradient(-R * 2.8, 0, R * 2.8, 0);
      grd.addColorStop(0, hexA(col.a, .95)); grd.addColorStop(.5, hexA(col.a, .5)); grd.addColorStop(1, hexA(col.b, .5));
      g.save(); g.rotate(TILT); g.scale(1, FLAT);
      g.lineWidth = R * .85; g.strokeStyle = grd; g.beginPath(); g.arc(0, 0, R * 2.05, from, to); g.stroke();
      g.lineWidth = R * .2; g.strokeStyle = hexA(col.ink, .22); g.beginPath(); g.arc(0, 0, R * 1.62, from, to); g.stroke();
      g.restore();
    }
    function sprite() {
      const s = Math.ceil(R * 6.4), m = s / 2;
      const c = document.createElement("canvas"); c.width = s; c.height = s;
      const g = c.getContext("2d"); g.translate(m, m);
      const glow = g.createRadialGradient(0, 0, R * .9, 0, 0, R * 3.1);
      glow.addColorStop(0, hexA(col.a, col.light ? .22 : .32)); glow.addColorStop(.5, hexA(col.b, col.light ? .08 : .12)); glow.addColorStop(1, hexA(col.b, 0));
      g.fillStyle = glow; g.fillRect(-m, -m, s, s);
      ring(g, Math.PI, Math.PI * 2);                                     // far half of the disk (behind)
      g.save(); g.rotate(TILT);                                          // its light bent up over the top, and under
      g.lineWidth = R * .3; g.strokeStyle = hexA(col.a, .7);
      g.beginPath(); g.ellipse(0, -R * .06, R * 1.34, R * 1.2, 0, Math.PI * 1.06, Math.PI * 1.94); g.stroke();
      g.lineWidth = R * .14; g.strokeStyle = hexA(col.a, .45);
      g.beginPath(); g.ellipse(0, R * .05, R * 1.22, R * 1.1, 0, Math.PI * .08, Math.PI * .92); g.stroke();
      g.restore();
      g.fillStyle = col.light ? "#17112a" : col.bg; g.beginPath(); g.arc(0, 0, R, 0, Math.PI * 2); g.fill();   // the shadow
      g.lineWidth = Math.max(1, R * .05); g.strokeStyle = hexA(col.ink, col.light ? .7 : .85);
      g.shadowColor = col.a; g.shadowBlur = R * .35; g.beginPath(); g.arc(0, 0, R * 1.03, 0, Math.PI * 2); g.stroke(); g.shadowBlur = 0;
      ring(g, 0, Math.PI);                                               // near half, in front of the shadow
      spr = c; sw = s;
      hole.width = W; hole.height = H; hg.clearRect(0, 0, W, H); hg.drawImage(spr, cx - sw / 2, cy - sw / 2);
    }
    const edge = (x) => (W >= cv.parentElement.clientWidth * dpr - 2 ? 1 : Math.max(0, Math.min(1, x / (W * .28))));   // fade in from the left edge
    function star(x, y, st, mag, ux, uy) {
      if ((x - cx) ** 2 + (y - cy) ** 2 < R * R * 1.05) return;        // hidden by the shadow
      ctx.globalAlpha = Math.min(1, st.a * (.55 + mag * .45)) * (col.light ? .4 : 1) * edge(x);
      const len = mag > 1.2 ? st.s * mag * 1.4 : 0;                     // magnified images stretch along the ring
      if (len) {
        ctx.lineWidth = st.s; ctx.beginPath();
        ctx.moveTo(x - uy * len, y + ux * len); ctx.lineTo(x + uy * len, y - ux * len); ctx.stroke();
      } else ctx.fillRect(x, y, st.s, st.s);
    }
    function draw(now) {
      const dt = Math.min(.1, Math.max(0, (now - (lastT || now)) / 1000)); lastT = now;
      ctx.clearRect(0, 0, W, H);
      const ink = col.light ? col.ink : "#ffffff";
      ctx.fillStyle = ink; ctx.strokeStyle = ink; ctx.lineCap = "round";
      for (const st of stars) {
        st.x -= st.v * dt * 5;
        if (st.x < -6) { st.x = W + 6; st.y = rnd() * H; }
        const dx = st.x - cx, dy = st.y - cy, b = Math.hypot(dx, dy) || .01;
        if (b > E * 7) {                                                 // far away: the bend is under a pixel
          ctx.globalAlpha = st.a * (col.light ? .4 : 1) * edge(st.x); ctx.fillRect(st.x, st.y, st.s, st.s); continue;
        }
        const ux = dx / b, uy = dy / b;
        const u = b / E, q = Math.sqrt(u * u + 4), k = (u * u + 2) / (u * q);
        const rp = (b + E * q) / 2;                                      // sqrt(b² + 4E²) = E·q
        star(cx + ux * rp, cy + uy * rp, st, Math.min(5, (k + 1) / 2), ux, uy);
        if (u < 2.6) {                                                   // the second, fainter image on the far side
          const rm = (b - E * q) / 2;
          if (-rm > R * 1.04) star(cx + ux * rm, cy + uy * rm, st, Math.min(3, (k - 1) / 2), ux, uy);
        }
      }
      const cs = Math.cos(TILT), sn = Math.sin(TILT);
      const pos = (r, th) => { const x = Math.cos(th) * r, y = Math.sin(th) * r * FLAT; return [cx + x * cs - y * sn, cy + x * sn + y * cs]; };
      ctx.lineWidth = 1.5 * dpr;
      for (const m of motes) {
        const om = 1.1 * Math.pow(R / m.r, 1.5) * m.w;                   // Kepler-ish: faster as it falls
        m.th += om * dt; m.r -= (R * R * .5 / m.r) * dt * m.w * .32;
        if (m.r < R * 1.06) { Object.assign(m, spawn(false)); continue; }
        const [x, y] = pos(m.r, m.th), [px, py] = pos(m.r + R * .02, m.th - om * .16);
        if (Math.sin(m.th) < 0 && (x - cx) ** 2 + (y - cy) ** 2 < R * R) continue;   // behind the hole
        ctx.globalAlpha = Math.min(1, (m.r - R) / (R * .9)) * .9;
        ctx.strokeStyle = m.c ? col.b : col.a;
        ctx.beginPath(); ctx.moveTo(px, py); ctx.lineTo(x, y); ctx.stroke();
      }
      ctx.globalAlpha = 1; cv._frames++;
    }
    const FPS = 20;   // under the 30 fps cap: measured 2026-11-24, 30 fps alone was ~10% of a core in a real window
    const running = () => !document.hidden && onscreen && !RM.matches;
    // 12-09 lean: ask for a frame only when one is due. A rAF every vsync (60/s) to draw 20 made Chrome run a full
    // main-thread frame (style recalc for all ~58 CSS animations) 60 times a second: idle 21-40% main thread at 4x CPU,
    // 601 recalcs/10 s; with rAF stopped, 0.2% and 0. The timeout keeps raf non-zero, so wake() still sees "scheduled".
    function loop(now) {
      raf = 0;
      if (!running()) return;
      lastDraw = now; draw(now); cityFrame(now);
      raf = setTimeout(() => { raf = requestAnimationFrame(loop); }, Math.max(0, 1000 / FPS - (performance.now() - now) - 10));
    }
    function wake() { if (running() && !raf) { lastT = performance.now(); raf = requestAnimationFrame(loop); } }
    new ResizeObserver(() => { setup(); wake(); }).observe(cv);
    if ("IntersectionObserver" in window) {
      new IntersectionObserver((es) => { onscreen = es.some((e) => e.isIntersecting); wake(); }).observe(cv);
    }
    document.addEventListener("visibilitychange", wake);
    RM.addEventListener("change", () => { if (RM.matches) draw(performance.now()); wake(); });
    matchMedia("(prefers-color-scheme: light-off)").addEventListener("change", colors);
    return { colors, wake, running };
  })();

  /* ---------- greeting, date, state ---------- */
  function hello(who) {
    const now = window.HomeGarden ? window.HomeGarden.now() : new Date(), h = now.getHours();   // 12-17: preview time pin
    const part = h < 5 ? "Still up" : h < 12 ? "Good morning" : h < 17 ? "Good afternoon" : h < 22 ? "Good evening" : "Good night";
    $("hello").textContent = who ? part + ", " + who : part;
    $("date").textContent = now.toLocaleDateString([], { weekday: "long", month: "long", day: "numeric" });
  }
  function setState(level, text) {
    const s = $("state"), d = s.querySelector(".dot");
    d.dataset.s = level === 0 ? "ok" : level === 1 ? "warn" : level === 2 ? "bad" : "unknown";
    if (text !== lastState) { $("state-t").textContent = text; lastState = text; }  // only real changes are announced
    const was = document.documentElement.dataset.alert;
    document.documentElement.dataset.alert = String(level ?? "");
    if (was !== document.documentElement.dataset.alert) lens.colors();   // the horizon glows amber/red with the alert
  }

  /* ---------- weather where you are (v2.2) ----------
     GET wx: the server looks the visitor's city up from the connection's address (never sent by this page, never
     kept) and answers in the day card's shape. Home (LAN, Tailscale, mobile carrier NAT) = the same home weather. */
  // 12-09 Jason: "Don't just show Clifton Park, I don't live there anymore": no home town. The phone's location
  // (rounded to 1 decimal, about 11 km) when the browser allows it, else the address's city, else a button.
  const wx = { home: null, data: null, at: 0, busy: false, ask: false, askable: false, saved: false };
  const WX_KEY = "home-wx-at";   // 12-09 "remember me": the last located place, this browser only
  function wxSaved() { try { const v = localStorage.getItem(WX_KEY); return /^-?[\d.]+,-?[\d.]+$/.test(v || "") ? v : null; } catch (e) { return null; } }
  function wxSave(at) { try { at ? localStorage.setItem(WX_KEY, at) : localStorage.removeItem(WX_KEY); } catch (e) { /* private window */ } }
  async function wxPerm() {
    try { return (await navigator.permissions.query({ name: "geolocation" })).state; } catch (e) { return "prompt"; }
  }
  function wxWhere() {   // only call when allowed or after a tap: the browser shows its own prompt
    return new Promise((ok) => {
      if (!navigator.geolocation) return ok(null);
      navigator.geolocation.getCurrentPosition(
        (p) => ok(`${p.coords.latitude.toFixed(1)},${p.coords.longitude.toFixed(1)}`), () => ok(null),
        { enableHighAccuracy: false, maximumAge: 30 * 60000, timeout: 10000 });
    });
  }
  function dayFrom(base, w) {
    const deg = "°";
    return { ...base, title: w.place || base.title, icon: w.icon || base.icon, home: w.home !== false, status: "ok",
             now: { temp: w.temp, feels: w.feels, word: w.word }, hours: Array.isArray(w.hours) ? w.hours : [],
             items: [{ label: "High", value: w.hi, unit: deg }, { label: "Low", value: w.lo, unit: deg },
                     { label: "Rain", value: w.rain, unit: "%" }, { label: "Wind", value: w.wind, unit: " " + (w.wind_unit || "mph") },
                     { label: "Sunset", value: w.sunset }] };
  }
  function wxList() {   // 12-09: one card, where you are (WAS home + where you are; home was Clifton Park)
    if (!wx.home) return [];
    if (wx.data) return [{ ...dayFrom(wx.home, wx.data), askable: wx.askable, saved: wx.saved }];
    return [{ ...wx.home, title: "Weather", home: false, status: "unknown", now: null, hours: [], items: [],
              ask: wx.ask, wait: !wx.ask }];
  }
  async function wxRefresh(force, tapped) {
    if (!wx.home || wx.busy || paused || document.hidden || (!force && Date.now() - wx.at < WX_EVERY)) return;
    wx.busy = true; wx.at = Date.now();
    try {
      const perm = await wxPerm();
      let at = tapped || perm === "granted" ? await wxWhere() : null;
      if (at) wxSave(at);
      wx.saved = !at && !!wxSaved();
      at = at || wxSaved();
      const r = await fetch(at ? `wx?at=${encodeURIComponent(at)}` : "wx",
                            { cache: "no-store", credentials: "same-origin", headers: { "X-Home": "1" } });
      if (r.ok) {
        const d = await r.json();
        wx.askable = perm !== "denied" && !!navigator.geolocation;
        if (d && typeof d.temp === "number") { wx.data = d; wx.ask = false; }
        else if (d && d.none) { wx.data = null; wx.ask = true; }
        cards($("bento"), wxList()); if (document.documentElement.dataset.theme !== "garden") rocks.all();
        if (window.HomeGarden) { if (wx.data) window.HomeGarden.weather(wx.data.icon); window.HomeGarden.cards(); }
      }
    } catch (e) { /* keep what is shown */ }
    wx.busy = false;
  }

  /* ---------- render ---------- */
  function cards(box, list) {
    const frag = document.createDocumentFragment();
    list.forEach((c) => { try { frag.append((KIND[c.kind] || KIND.list)(c)); } catch (e) { /* one bad card never blanks the page */ } });
    box.replaceChildren(frag);
  }
  function render(d) {
    const scene = d && Object.prototype.hasOwnProperty.call(SCENES, d.layout) ? d.layout : null;
    if (scene && !VIEW && !wantsList()) { location.replace(`scenes/${scene}/`); return; }
    const sv = $("scene-view");
    sv.hidden = !scene;
    if (scene) { sv.href = `scenes/${scene}/?view=scene`; sv.textContent = SCENES[scene]; }
    me = d;
    const root = document.documentElement;
    themes.server = d.theme; themes.owner = d.role === "owner";
    themes.apply(themes.pick());
    hello(typeof d.who === "string" ? d.who : "");
    const all = Array.isArray(d.cards) ? d.cards : [];
    const apps = all.filter((c) => c.kind === "app"), rest = all.filter((c) => c.kind !== "app");
    // Jason, 11-24: weather at the very top, then the person's apps, then everything else, metrics last
    const day = rest.filter((c) => c.kind === "day"), metrics = rest.filter((c) => c.zone === "metrics");
    // v2.2 order for everyone: notes/profile, shelf, the rest as the server ordered it, photos last
    const RANK = { notes: 0, shelf: 1, photos: 3 };
    const others = rest.filter((c) => c.kind !== "day" && c.zone !== "metrics")
      .map((c, i) => [c, i]).sort((a, b) => ((RANK[a[0].kind] ?? 2) - (RANK[b[0].kind] ?? 2)) || a[1] - b[1]).map((x) => x[0]);

    barN = 0;
    wx.home = day[0] || null;
    cards($("bento"), wx.home ? wxList() : day);
    if (wx.home && wx.home.endpoint === "wx") wxRefresh(false);
    if (!(cal.node && cal.node.contains(document.activeElement))) cards($("more"), others);
    $("more-sec").hidden = !others.length;
    cards($("metrics"), metrics);
    $("metrics-sec").hidden = !metrics.length;
    $("metrics-sum").textContent = d.role === "owner" ? "Only you and people you allow see this."
                                                       : "Shared with you by the owner of this site.";

    const shelves = $("shelves"); const order = []; const by = {};
    apps.forEach((c) => { const k = c.shelf || "More"; if (!by[k]) { by[k] = []; order.push(k); } by[k].push(c); });
    const f2 = document.createDocumentFragment();
    order.forEach((k, i) => {
      const sec = el("section", "shelf"); const hid = "shelf-" + i;
      const h = el("h3", null, k); h.id = hid; sec.setAttribute("aria-labelledby", hid);
      const ul = el("ul", "apps"); by[k].forEach((c) => ul.append(appTile(c)));
      sec.append(h, ul); f2.append(sec);
    });
    shelves.replaceChildren(f2);
    fadeLogs();
    $("apps-sec").hidden = !apps.length;
    starfield.lines();
    if (document.documentElement.dataset.theme !== "garden") { rocks.all(); rocks.belt(); }   // 12-09 rocks; 12-17 not under Garden
    if (window.HomeGarden) window.HomeGarden.cards();   // 12-17 garden: flower photos in the cards
    themes.first();
    const down = apps.filter((c) => c.status === "bad").length;
    $("apps-sum").textContent = apps.length ? (down ? `${down} of ${apps.length} not answering` : `All ${apps.length} online`) : "";

    if (d.alert && "level" in d.alert) setState(d.alert.level, d.alert.text || "");
    else if (!apps.length) setState(null, "Your cards are ready.");
    else setState(down ? 1 : 0, down ? `${down} of your apps ${down === 1 ? "is" : "are"} not answering.` : "Everything you use is online.");
    lastAt = d.at || null; tick();

    const cty = d.city || {};
    city.live = cty.live === true;
    if (typeof cty.bps === "number" && !city.net) city.bps = cty.bps;
    if (d.metrics === true && !city.netTimer) { city.net = true; city.netTimer = setInterval(cityNet, NET_EVERY); cityNet(); }
    cityDraw();
  }
  /* Only what is on screen animates: each section (and the header) gets data-awake="1" while visible. A section's
     bars charge the first time it is seen, then only breathe (class "charged", 2.2 s later). */
  /* ---------- stars (12-09, part 1/7 of the v2 redesign; Jason "go" on the 11-04 plan) ----------
     Constellation: on wide screens the stars of each row are joined by faint lines (one SVG per shelf, behind the
     cards' text, redrawn when the layout changes). Eclipse: opening a card plays a 0.6 s flare + dark disk + corona +
     fade, then navigates; the page we come back to plays it in reverse. Reduced motion: none of it. */
  const starfield = (() => {
    // 12-17 Jason wants to see things move even when the phone asks for less: home-motion=force overrides the system
    const forced = () => { try { return localStorage.getItem("home-motion") === "force"; } catch (er) { return false; } };
    const sysStill = () => window.matchMedia("(prefers-reduced-motion: reduce)").matches && !forced();
    // 12-09 Jason: "a motion off button" -> localStorage home-motion=off, <html class="still">
    const userStill = () => { try { return localStorage.getItem("home-motion") === "off"; } catch (er) { return false; } };
    const still = () => sysStill() || userStill();
    function motionBtn() {
      const b = $("motion-btn"); if (!b) return;
      const off = still(); document.documentElement.classList.toggle("still", userStill());
      if (forced()) document.documentElement.dataset.motion = "force"; else delete document.documentElement.dataset.motion;
      // 12-17 Jason: the label reads as the STATE (it read "Motion off" while things moved). Pressed = moving.
      b.setAttribute("aria-pressed", String(!off)); b.disabled = false;
      b.textContent = sysStill() ? "Motion: off (phone setting)" : off ? "Motion: off" : "Motion: on";
      b.title = off ? "Tap to let things move" : "Tap to stop the moving things";
    }
    document.addEventListener("click", (e) => { if (!e.target.closest || !e.target.closest("#motion-btn")) return;
      const sys = window.matchMedia("(prefers-reduced-motion: reduce)").matches;   // phone asks for less: force / back off
      try { localStorage.setItem("home-motion", sys ? (forced() ? "off" : "force") : userStill() ? "on" : "off"); } catch (er) { /* private mode */ }
      motionBtn(); if (window.HomeGarden && window.HomeGarden.critters) window.HomeGarden.critters(); });
    motionBtn();
    const wide = () => window.matchMedia("(min-width: 900px)").matches;
    const KEY = "eclipse-back";
    function lines() {
      document.querySelectorAll(".shelf").forEach((sec) => {
        let svg = sec.querySelector("svg.constel");
        if (!wide()) { if (svg) svg.remove(); return; }
        if (!svg) { svg = document.createElementNS("http://www.w3.org/2000/svg", "svg"); svg.setAttribute("class", "constel");
          svg.setAttribute("aria-hidden", "true"); sec.prepend(svg); }
        const box = sec.getBoundingClientRect(); svg.setAttribute("viewBox", `0 0 ${box.width} ${box.height}`);
        const pts = [...sec.querySelectorAll(".app .glyph")].map((g) => { const r = g.getBoundingClientRect();
          return [r.left + r.width / 2 - box.left, r.top + r.height / 2 - box.top, r.width / 2]; });
        let d = "";
        for (let i = 1; i < pts.length; i++) {            // same row only (a line down would cross the text)
          const [x1, y1, r1] = pts[i - 1], [x2, y2, r2] = pts[i];
          if (Math.abs(y2 - y1) > 60 || x2 < x1) continue;
          const len = Math.hypot(x2 - x1, y2 - y1), ux = (x2 - x1) / len, uy = (y2 - y1) / len;
          d += `M${(x1 + ux * (r1 + 6)).toFixed(1)} ${(y1 + uy * (r1 + 6)).toFixed(1)}L${(x2 - ux * (r2 + 6)).toFixed(1)} ${(y2 - uy * (r2 + 6)).toFixed(1)}`;
        }
        svg.innerHTML = d ? `<path d="${d}"/>` : "";
      });
    }
    let rt = 0; window.addEventListener("resize", () => { clearTimeout(rt); rt = setTimeout(lines, 150); });
    if (document.fonts && document.fonts.ready) document.fonts.ready.then(lines);
    function layer(x, y, s, c) {
      const o = el("div", "eclipse"); o.setAttribute("aria-hidden", "true");
      o.style.setProperty("--x", x + "px"); o.style.setProperty("--y", y + "px"); o.style.setProperty("--s", s + "px");
      if (c) o.style.setProperty("--c", c);
      o.append(el("i", "ec-star"), el("i", "ec-disk"), el("i", "ec-corona"), el("i", "ec-veil"));
      document.body.append(o); return o;
    }
    const T = { duration: 600, easing: "cubic-bezier(.4, 0, .2, 1)", fill: "both" };
    function play(o, back) {
      const st = o.querySelector(".ec-star"), dk = o.querySelector(".ec-disk"), co = o.querySelector(".ec-corona"),
            vl = o.querySelector(".ec-veil"), dir = back ? "reverse" : "normal", t = Object.assign({}, T, { direction: dir });
      st.animate([{ transform: "scale(1)", opacity: .9 }, { transform: "scale(1.7)", opacity: 1, offset: .3 },
                  { transform: "scale(1.5)", opacity: 1, offset: .6 }, { transform: "scale(1.5)", opacity: 0 }], t);
      dk.animate([{ transform: "translateX(-140%)", opacity: 0 }, { transform: "translateX(-140%)", opacity: 1, offset: .2 },
                  { transform: "translateX(0)", opacity: 1, offset: .6 }, { transform: "translateX(0) scale(1.1)", opacity: 1 }], t);
      co.animate([{ transform: "scale(.6)", opacity: 0 }, { transform: "scale(.6)", opacity: 0, offset: .5 },
                  { transform: "scale(1.25)", opacity: 1, offset: .75 }, { transform: "scale(1.6)", opacity: 0 }], t);
      return vl.animate([{ opacity: 0 }, { opacity: 0, offset: .55 }, { opacity: 1 }], t).finished;
    }
    document.addEventListener("click", (e) => {
      const a = e.target.closest && e.target.closest("a.app");
      if (!a || e.defaultPrevented || e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey || still()) return;
      if (a.target && a.target !== "_self") return;
      let u; try { u = new URL(a.href, location.href); } catch (er) { return; }
      if (!/^https?:$/.test(u.protocol) || !/(^|\.)example\.com$/.test(u.hostname) && u.origin !== location.origin) return;
      const g = a.querySelector(".glyph"); if (!g) return;
      e.preventDefault();
      const r = g.getBoundingClientRect(), x = r.left + r.width / 2, y = r.top + r.height / 2, c = a.style.getPropertyValue("--c");
      try { sessionStorage.setItem(KEY, JSON.stringify({ x, y, s: r.width, c, t: Date.now() })); } catch (er) { /* private mode */ }
      const go = () => { location.href = u.href; };
      play(layer(x, y, r.width, c), false).then(go, go);
      setTimeout(go, 900);                                  // never strand the visitor if an animation stalls
    });
    function back(fromCache) {
      document.querySelectorAll(".eclipse").forEach((o) => o.remove());   // the frozen layer from the back cache
      let v = null; try { v = JSON.parse(sessionStorage.getItem(KEY) || "null"); sessionStorage.removeItem(KEY); } catch (er) { /* none */ }
      if (!v || still() || Date.now() - v.t > 30 * 60 * 1000) return;
      const o = layer(v.x, v.y, v.s, v.c);
      play(o, true).then(() => o.remove(), () => o.remove());
    }
    window.addEventListener("pageshow", (e) => { if (e.persisted) back(true); });
    back(false);
    return { lines };
  })();

  function awake() {
    const parts = [document.querySelector(".top"), ...document.querySelectorAll("main > section")];
    if (!("IntersectionObserver" in window)) { parts.forEach((x) => { x.dataset.awake = "1"; }); return; }
    const io = new IntersectionObserver((es) => es.forEach((e) => {
      const x = e.target; x.dataset.awake = e.isIntersecting ? "1" : "0";
      if (e.isIntersecting && !x.dataset.seen) { x.dataset.seen = "1"; setTimeout(() => x.classList.add("charged"), 2200); }
    }), { rootMargin: "80px" });
    parts.forEach((x) => io.observe(x));
  }
  function tick() { $("updated").textContent = lastAt ? "Updated " + ago(lastAt) : ""; }

  /* 12-17 speed: garden.js is fetched only when Garden is chosen or the first-visit picker needs it (theme-boot.js
     preloads it for saved-Garden visitors). Calls queue on one promise; a failed load leaves the plain palette. */
  let gardenP = null;
  function withGarden(fn) {
    if (window.HomeGarden) { fn(window.HomeGarden); return; }
    if (!gardenP) gardenP = new Promise((done) => {
      const m = document.querySelector('meta[name="garden-src"]'), sc = document.createElement("script");
      sc.src = m ? m.content : "garden.js"; sc.onload = done; sc.onerror = done; document.head.append(sc);
    });
    gardenP.then(() => { if (window.HomeGarden) fn(window.HomeGarden); });
  }

  /* ---------- themes (beta 12-09, part 3/7): the picker + applying one ----------
     Palettes live in themes/<name>.css. The choice is kept in this browser (localStorage "home-theme"); with none
     saved the owner gets Deep Space (the home theme) and everyone else the server's theme. Harbor and ember retired
     12-09: they show as Horizon. Switching recolours the canvases (lens + city) once; nothing else re-renders. */
  const themes = (() => {
    const LIST = [["deep-space", "Deep Space"], ["garden", "Garden"]];   // 12-17 Horizon/Aurora/Grove retired (Jason)   // 12-17 Garden (garden.js)
    const TC = { "deep-space": ["#050306", "#f8f2ec"], horizon: ["#07050d", "#f4f1fa"], aurora: ["#04090c", "#eef6f4"],
                 grove: ["#060b09", "#f1f5f0"], garden: ["#a9d3ef", "#a9d3ef"] };
    const ALIAS = { harbor: "deep-space", ember: "deep-space", horizon: "deep-space", aurora: "deep-space", grove: "deep-space" };
    const ok = (t) => Object.prototype.hasOwnProperty.call(TC, t);
    const st = { server: null, owner: false };
    function saved() { try { return localStorage.getItem("home-theme"); } catch (e) { return null; } }
    st.pick = () => {
      const s = ALIAS[saved()] || saved(); if (ok(s)) return s;
      if (st.owner) return "deep-space";
      const t = ALIAS[st.server] || st.server; return ok(t) ? t : "deep-space";
    };
    st.apply = (t) => {
      if (!ok(t)) return;
      // 12-17: theme-boot.js already set data-theme, so the first apply always counts as a change (starts Garden etc.)
      const root = document.documentElement, changed = root.dataset.theme !== t || !st.applied; st.applied = true;
      root.dataset.theme = t;
      $("tc-dark").content = TC[t][0]; $("tc-light").content = TC[t][1];   // the phone's bar matches the page
      for (const b of document.querySelectorAll(".tpill")) b.setAttribute("aria-pressed", String(b.dataset.t === t));
      if (changed) {
        if (t === "garden") withGarden((G) => { G.on(true); if (wx.data) G.weather(wx.data.icon); });   // 12-17 lazy
        else { if (window.HomeGarden) window.HomeGarden.on(false); setTimeout(() => { rocks.all(); rocks.belt(); }); }   // after rocks exists
        lens.colors();
        if (city.cv) { citySprites(); city.dirty = true; cityFrame(performance.now(), true); }
      }
    };
    const box = $("themes");
    if (box) {
      for (const [t, label] of LIST) {
        const b = document.createElement("button");
        b.type = "button"; b.className = "tpill"; b.dataset.t = t; b.setAttribute("aria-pressed", "false");
        const sw = document.createElement("span"); sw.className = "sw"; sw.dataset.theme = t; sw.setAttribute("aria-hidden", "true");
        b.append(sw, label);
        b.addEventListener("click", () => { try { localStorage.setItem("home-theme", t); } catch (e) { /* private mode */ } st.apply(t); });
        box.append(b);
      }
    }
    st.choose = (t) => { try { localStorage.setItem("home-theme", t); } catch (e) { /* private mode */ } st.apply(t); };
    st.first = () => { if (!ok(saved())) withGarden((G) => G.picker({ saved: false, choose: st.choose })); };   // 12-17 first visit: Space or Garden
    const s0 = saved(); if (ok(s0)) st.apply(s0);   // before me.json arrives, so a saved theme does not flash
    return st;
  })();

  /* ---------- rocks in the cards (12-09, Jason: "asteroids and rings ... in the cards") ----------
     One decorative SVG per card / app tile, seeded by its title (same rock every load, every theme). Asteroids glow
     through cracks in cyan, magenta, lime or amber (spec 11-28); ringed planets take the theme's own colours. */
  const rocks = (() => {
    const NS = "http://www.w3.org/2000/svg", NEON = ["#3ff0ff", "#ff4fd8", "#b6ff3b", "#ffb52e"];
    let uid = 0;
    const mk = (tag, attrs) => { const e = document.createElementNS(NS, tag); for (const k in attrs) e.setAttribute(k, attrs[k]); return e; };
    function rng(seed) { let s = seed || 1; return () => ((s = (s * 1664525 + 1013904223) >>> 0) / 4294967296); }
    function seedOf(t) { let h = 2166136261; for (const ch of String(t)) h = Math.imul(h ^ ch.charCodeAt(0), 16777619) >>> 0; return h; }
    function grad(id, stops) {   // radial gradient whose colours come from the theme (CSSOM, so CSP-safe)
      const g = mk("radialGradient", { id, cx: "35%", cy: "30%", r: "75%" });
      for (const [off, col] of stops) { const s = mk("stop", { offset: off }); s.style.stopColor = col; g.append(s); }
      return g;
    }
    function asteroid(r) {
      const id = "rk" + (++uid), svg = mk("svg", { viewBox: "0 0 100 100", "aria-hidden": "true", focusable: "false" });
      const defs = mk("defs", {}); defs.append(grad(id, [["0%", "color-mix(in oklab, var(--ink-2) 75%, var(--surface-2))"],
        ["55%", "color-mix(in oklab, var(--ink-3) 45%, var(--surface-2))"], ["100%", "color-mix(in oklab, var(--bg) 70%, var(--surface-2))"]]));
      svg.append(defs);
      const n = 11 + Math.floor(r() * 3), pts = [];
      for (let i = 0; i < n; i++) {
        const a = (i / n) * Math.PI * 2 + r() * .25, rad = 31 + r() * 13;
        pts.push([50 + Math.cos(a) * rad, 50 + Math.sin(a) * rad * (.82 + r() * .12)]);
      }
      let d = "";   // quadratic curves through edge midpoints: rough, not spiky
      pts.forEach((p, i) => { const q = pts[(i + 1) % n], m = [(p[0] + q[0]) / 2, (p[1] + q[1]) / 2];
        d += (i ? ` Q${p[0].toFixed(1)},${p[1].toFixed(1)} ` : `M${m[0].toFixed(1)},${m[1].toFixed(1)} `) + `${m[0].toFixed(1)},${m[1].toFixed(1)}`; });
      const body = mk("path", { d: d + " Z" }); body.style.fill = `url(#${id})`;
      body.style.stroke = "color-mix(in oklab, var(--line) 70%, var(--ink-3))"; body.style.strokeWidth = "1";
      svg.append(body);
      for (let k = 0, c = 2 + Math.floor(r() * 2); k < c; k++) {   // craters: a dark bowl with a lit lower rim
        const cx = 34 + r() * 32, cy = 34 + r() * 30, rr = 3 + r() * 5;
        const bowl = mk("ellipse", { cx, cy, rx: rr, ry: rr * .8 }); bowl.style.fill = "color-mix(in oklab, var(--bg) 55%, transparent)";
        const rim = mk("path", { d: `M${cx - rr},${cy} A${rr},${rr * .8} 0 0 0 ${cx + rr},${cy}`, fill: "none" });
        rim.style.stroke = "color-mix(in oklab, var(--ink-3) 45%, transparent)"; rim.style.strokeWidth = ".8";
        svg.append(bowl, rim);
      }
      const col = NEON[Math.floor(r() * NEON.length)];
      for (let k = 0, c = 1 + Math.floor(r() * 2); k < c; k++) {   // glowing cracks: a short random walk, kept inside the rock (x <= ~75)
        let x = 30 + r() * 10, y = 38 + r() * 24, p = `M${x.toFixed(1)},${y.toFixed(1)}`;
        for (let s = 0; s < 5; s++) { x += 3 + r() * 4; y += (r() - .5) * 9; p += ` L${x.toFixed(1)},${y.toFixed(1)}`; }
        const cr = mk("path", { d: p, class: "crack glow" }); cr.style.stroke = col; cr.style.setProperty("--g", col);
        svg.append(cr);
      }
      return svg;
    }
    function planet(r) {
      const id = "pl" + (++uid), svg = mk("svg", { viewBox: "0 0 100 100", "aria-hidden": "true", focusable: "false" });
      const defs = mk("defs", {}); defs.append(grad(id, [["0%", "color-mix(in oklab, var(--accent) 75%, var(--ink))"],
        ["55%", "color-mix(in oklab, var(--accent) 45%, var(--surface-2))"], ["100%", "var(--bg)"]]));
      svg.append(defs);
      const tilt = -14 - r() * 16, g = mk("g", { transform: `rotate(${tilt.toFixed(1)} 50 50)` });
      const back = mk("path", { d: "M5,50 A45,12 0 0 1 95,50", class: "ring" });
      const front = mk("path", { d: "M5,50 A45,12 0 0 0 95,50", class: "ring" });
      const RING = ["--ring-a", "--flare", "--ring-b"][Math.floor(r() * 3)];   // design review 12-09: planets were all one ring colour
      for (const x of [back, front]) x.style.stroke = `color-mix(in oklab, var(${RING}) 80%, transparent)`;
      back.style.opacity = ".55";
      const ball = mk("circle", { cx: 50, cy: 50, r: 18 + r() * 11 }); ball.style.fill = `url(#${id})`;
      const band = mk("ellipse", { cx: 50, cy: 46, rx: 22, ry: 3 }); band.style.fill = "color-mix(in oklab, var(--ring-b) 35%, transparent)";
      g.append(back, ball, band, front); svg.append(g);
      return svg;
    }
    function add(node, title, rock) {   // 12-09 later, Jason: "not liking the asteroids in the cards themselves":
      if (!node || node.querySelector(":scope > .deco")) return;   // the box stays (it carries the faded AI art), no rock
      const box = document.createElement("span");
      box.className = "deco"; box.setAttribute("aria-hidden", "true");
      if (rock) { const r = rng(seedOf(title || "card")); box.append(r() < .7 ? asteroid(r) : planet(r)); }
      node.prepend(box);
    }
    /* 12-09, Jason: "space junk like satellites and more realistic rocks ... pixelated", then planets (lava, ice,
       ringed gas, ocean, X-shaped, block giant, domed-city cube), a black hole, then "Can my GPU make these so they are
       pre-rendered ... a variety, not big" (answer: bake from the current art). The pixel art is now baked once into
       wall/junk/<kind>-<n>.webp (35 KB for all 149, some recoloured) by scratchpad space-junk/bake/bake.py from junk-gen.js; the page only
       picks a random variant of each per visit. Counts below must match junk/manifest.json. Specks stay box-shadow dots. */
    const JUNK = { rock: 16, sat: 4, lava: 16, ice: 16, gas: 16, sea: 16, x: 16, giant: 12, city: 12, hole: 10, sun: 15 };   // incl. recoloured copies
    function sprite(kind, r) {
      const im = document.createElement("img");
      im.src = `junk/${kind}-${Math.floor(r() * JUNK[kind])}.webp?v=20261209k`; im.alt = ""; im.decoding = "async";
      return im;
    }
    function specks(r, n, size) {   // dots over the cards: one element, box-shadow dots, twice across so the loop is seamless
      const sp = document.createElement("span"); sp.className = "specks";
      const dots = [];
      for (let i = 0; i < n; i++) {
        const x = (r() * 100).toFixed(1), y = (r() * 100).toFixed(1), a = (.35 + r() * .45).toFixed(2);
        const col = `color-mix(in oklab, var(--ink-2) ${Math.round(a * 100)}%, transparent)`;
        dots.push(`${x}vw ${y}vh 0 0 ${col}`, `${(+x + 100).toFixed(1)}vw ${y}vh 0 0 ${col}`);
      }
      sp.style.setProperty("--px", size + "px"); sp.style.boxShadow = dots.join(", ");
      return sp;
    }
    function belt() {   // 12-09: rocks, satellites and planets drifting through and over the cards; built once, CSS moves them
      const sec = $("apps-sec");
      if (!sec || sec.querySelector(":scope > .belt")) return;
      const b = document.createElement("div"); b.className = "belt"; b.setAttribute("aria-hidden", "true");
      const r = rng((Date.now() % 1e9) + 1);   // a new mix each visit
      const add = (cls, kind, y, s, dur, dy, rot, o) => {
        const d = document.createElement("span"); d.className = cls;
        d.style.setProperty("--y", y.toFixed(1) + "%"); d.style.setProperty("--s", s.toFixed(0) + "px");
        d.style.setProperty("--dur", dur.toFixed(0) + "s"); d.style.setProperty("--del", "-" + (r() * dur).toFixed(0) + "s");
        d.style.setProperty("--dy", dy.toFixed(0) + "px"); d.style.setProperty("--rot", rot.toFixed(0) + "deg");
        if (o) d.style.setProperty("--o", o.toFixed(2));
        if (cls === "drift world") {   // Jason: "a random spin, very slow": one turn in 1.5-5 min, either way, own phase
          const t = 90 + r() * 210; d.style.setProperty("--sdur", t.toFixed(0) + "s");
          d.style.setProperty("--spin", (r() < .5 ? -360 : 360) + "deg"); d.style.setProperty("--sdel", "-" + (r() * t).toFixed(0) + "s");
        }
        d.append(sprite(kind, r)); b.append(d);
      };
      /* Jason: "Less junk at once and it disappears at the top and bottom of the screen": 3 rocks, 1 satellite, 4 of
         the 8 planet kinds per visit, 2 far ones; every --y kept in 10-78% so nothing is cut at the screen edge
         (the .belt mask fades the last 8% at the top and bottom instead). */
      for (let i = 0; i < 3; i++) add("drift", "rock", 12 + i * 24 + r() * 10, 30 + r() * 34, 42 + r() * 36, (r() - .5) * 120, (r() < .5 ? -1 : 1) * (120 + r() * 240));
      for (let i = 0; i < 1; i++) add("drift sat", "sat", 20 + r() * 50, 54 + r() * 22, 80 + r() * 40, (r() - .5) * 60, (r() - .5) * 50);
      /* planets: slowest, barely turning so the light stays top left. Jason: "of the colors we have we need diff sizes":
         each gets a depth z, small = far away (slower, fainter), big = near. Plus 4 extra far-off small ones. */
      const BASE = { gas: 78, hole: 92, giant: 60, city: 60, sun: 64 };
      const world = (kind, y) => { const z = r(), base = BASE[kind] || 44;
        add("drift world", kind, y, base * (.45 + z * 1.05), 190 - z * 90 + r() * 30, (r() - .5) * 50, (r() - .5) * 30, .45 + z * .35); };
      // Jason: "suns of diff colors": one sun every visit (yellow, orange, red, blue or white), plus 3 random kinds
      const KINDS = ["sun", ...["lava", "ice", "gas", "sea", "x", "giant", "city", "hole"].sort(() => r() - .5).slice(0, 3)];
      KINDS.forEach((kind, i) => world(kind, 10 + i * 17 + r() * 8));
      const FAR = ["lava", "ice", "gas", "sea", "x"];
      for (let i = 0; i < 2; i++) { const kind = FAR[Math.floor(r() * FAR.length)], z = r() * .25;
        add("drift world", kind, 10 + r() * 68, 14 + z * 40, 220 + r() * 60, (r() - .5) * 30, (r() - .5) * 20, .4 + z * .4); }
      b.append(specks(r, 26, 2), specks(r, 12, 3));   // far dust, near dust
      for (let i = 0; i < 3; i++) {   // comets (Jason: "comets and asteroids to go over the front of the cards")
        const c = document.createElement("span"); c.className = "comet";
        c.style.setProperty("--y", (4 + i * 30 + r() * 12).toFixed(1) + "%");
        c.style.setProperty("--len", (90 + r() * 70).toFixed(0) + "px");
        c.style.setProperty("--ang", (12 + r() * 16).toFixed(1) + "deg");
        c.style.setProperty("--cdur", (16 + r() * 14).toFixed(0) + "s");
        c.style.setProperty("--cdel", "-" + (r() * 20 + i * 6).toFixed(0) + "s");
        b.append(c);
      }
      sec.append(b);
    }
    return {
      belt,
      all() {
        for (const a of document.querySelectorAll(".apps .app")) add(a, (a.querySelector("b") || a).textContent, false);
      },
    };
  })();

  async function load() {
    if (paused || document.hidden) return;
    try {
      const r = await fetch("me.json", { cache: "no-store", credentials: "same-origin" });
      if (!r.ok) throw new Error(String(r.status));
      render(await r.json());
      $("trouble").hidden = true;
    } catch (e) {
      const t = $("trouble");
      t.textContent = lastAt ? "Can't refresh your cards right now. Showing the last ones; trying again every minute."
                             : "Can't load your cards right now. Trying again every minute; reload the page to try now.";
      t.hidden = false;
      if (!lastAt) { $("bento").replaceChildren(); setState(null, "Your cards did not load."); }
    }
    calRefresh(false);
  }
  function schedule() { clearInterval(timer); timer = setInterval(() => { load(); }, EVERY); }

  $("pause").addEventListener("click", () => {
    paused = !paused;
    const b = $("pause");  // the label says what the button will do; no aria-pressed, so the name and state never disagree
    b.replaceChildren(icon(paused ? "play" : "pause"), el("span", null, paused ? "Resume updates" : "Pause updates"));
    if (!paused) load();
  });
  document.addEventListener("visibilitychange", () => { if (!document.hidden) load(); });
  /* shooting stars (home.css .sky): CSS only; paused while the tab is hidden so nothing moves that nobody sees */
  const stars = () => document.documentElement.classList.toggle("stars-off", document.hidden);
  document.addEventListener("visibilitychange", stars);
  stars();
  setInterval(tick, 15000);
  hello("");
  awake(); load(); schedule();
})();
