/* Genre buttons for Jellyfin Live TV (12-19, Jason: "menu buttons on the app ... so you can quickly go to that
   group of channels"). Loaded by start.sh's one script tag. Reads genre-groups.json (written nightly by
   merge_livetv.py: name + channel-number range per group, in menu order). A row of buttons appears on Live TV
   pages; a button opens a list of that group's channels with what is on now; a channel opens its Jellyfin page.
   Talks only to this Jellyfin server, with the signed-in user's own token. */
(function () {
  "use strict";
  var BAR_ID = "genre-bar";
  var groups = null, channels = null, loading = null, groupsP = null;

  function css() {
    if (document.getElementById("genre-bar-css")) return;
    var s = document.createElement("style");
    s.id = "genre-bar-css";
    s.textContent = [
      "#genre-bar{display:flex;gap:8px;overflow-x:auto;padding:8px 3.3% 12px;scrollbar-width:thin;",
      "overscroll-behavior-x:contain}",
      "#genre-bar button{flex:0 0 auto;min-height:44px;padding:0 16px;border-radius:22px;border:1px solid",
      " rgba(255,255,255,.28);background:rgba(255,255,255,.08);color:inherit;font:inherit;font-size:.95em;",
      "cursor:pointer;white-space:nowrap}",
      "#genre-bar button:focus-visible{outline:2px solid #00a4dc;outline-offset:2px}",
      "@media (hover:hover){#genre-bar button:hover{background:rgba(255,255,255,.16)}}",
      "#genre-dialog{max-width:min(560px,94vw);width:100%;max-height:86vh;padding:0;border:0;border-radius:12px;",
      "background:#181818;color:#eee}",
      "#genre-dialog::backdrop{background:rgba(0,0,0,.6)}",
      "#genre-dialog header{display:flex;align-items:center;justify-content:space-between;padding:12px 16px;",
      "border-bottom:1px solid rgba(255,255,255,.12);position:sticky;top:0;background:#181818}",
      "#genre-dialog h2{margin:0;font-size:1.2em}",
      "#genre-dialog .gb-close{min-width:44px;min-height:44px;border:0;background:none;color:inherit;",
      "font-size:1.4em;cursor:pointer;border-radius:8px}",
      "#genre-dialog .gb-close:focus-visible{outline:2px solid #00a4dc}",
      "#genre-dialog ul{list-style:none;margin:0;padding:4px 0;overflow-y:auto;max-height:calc(86vh - 70px);",
      "overscroll-behavior:contain}",
      "#genre-dialog a{display:flex;align-items:center;gap:12px;padding:8px 16px;min-height:48px;color:inherit;",
      "text-decoration:none}",
      "#genre-dialog a:focus-visible{outline:2px solid #00a4dc;outline-offset:-2px}",
      "@media (hover:hover){#genre-dialog a:hover{background:rgba(255,255,255,.08)}}",
      "#genre-dialog img{width:64px;height:36px;object-fit:contain;flex:0 0 64px}",
      "#genre-dialog .gb-num{font-variant-numeric:tabular-nums;opacity:.7;min-width:3.5em}",
      "#genre-dialog .gb-now{display:block;font-size:.85em;opacity:.75;overflow:hidden;text-overflow:ellipsis;",
      "white-space:nowrap}",
      "#genre-dialog .gb-text{min-width:0}",
      "#genre-dialog .gb-status{margin:0;padding:16px}"
    ].join("");
    document.head.appendChild(s);
  }

  function auth() {
    var api = window.ApiClient;
    if (api && api.accessToken && api.accessToken()) {
      return { base: api.serverAddress ? api.serverAddress() : "", token: api.accessToken(),
               user: api.getCurrentUserId(), server: api.serverId ? api.serverId() : "" };
    }
    try {
      var cred = JSON.parse(localStorage.getItem("jellyfin_credentials") || "{}");
      var s = (cred.Servers || [])[0] || {};
      if (s.AccessToken) return { base: "", token: s.AccessToken, user: s.UserId, server: s.Id || "" };
    } catch (e) { /* no stored login: buttons stay hidden */ }
    return null;
  }

  function getJSON(url, a) {
    return fetch(url, { headers: a ? { Authorization: 'MediaBrowser Token="' + a.token + '"' } : {} })
      .then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); });
  }

  // 12-19 optimize: the buttons need only genre-groups.json (2 KB). The channel list (no programmes: small) loads on
  // the first tap, and "Now:" is fetched per group for just its channels (was 662 KB on every Live TV visit).
  function loadGroups() {
    if (!groupsP) groupsP = getJSON("genre-groups.json?d=" + new Date().toISOString().slice(0, 10))
      .then(g => { groups = g; }).catch(e => { groupsP = null; throw e; });
    return groupsP;
  }
  function loadChannels() {
    if (loading) return loading;
    var a = auth();
    if (!a) return Promise.reject(new Error("not signed in"));
    loading = getJSON(a.base + "/LiveTv/Channels?UserId=" + encodeURIComponent(a.user) +
              "&Limit=3000&EnableUserData=false&EnableImageTypes=Primary&ImageTypeLimit=1&Fields=", a)
      .then(function (r) {
        channels = (r.Items || []).map(function (c) {
          return { id: c.Id, name: c.Name, num: parseFloat(c.ChannelNumber) || 0,
                   img: c.ImageTags && c.ImageTags.Primary, now: null, server: c.ServerId || a.server };
        }).sort(function (x, y) { return x.num - y.num; });
      }).catch(function (e) { loading = null; throw e; });
    return loading;
  }
  function loadNow(list) {
    var a = auth(), todo = list.filter(function (c) { return c.now === null; });
    if (!a || !todo.length) return Promise.resolve();
    var ids = todo.map(function (c) { return c.id; }).join(",");
    return getJSON(a.base + "/LiveTv/Programs?UserId=" + encodeURIComponent(a.user) + "&ChannelIds=" + ids +
                   "&IsAiring=true&EnableImages=false&EnableUserData=false&EnableTotalRecordCount=false&Fields=", a)
      .then(function (r) {
        var by = {}; (r.Items || []).forEach(function (p) { by[p.ChannelId] = p.Name; });
        todo.forEach(function (c) { c.now = by[c.id] || ""; });
      }).catch(function () { todo.forEach(function (c) { c.now = ""; }); });
  }

  function el(tag, attrs, text) {
    var n = document.createElement(tag);
    for (var k in attrs) n.setAttribute(k, attrs[k]);
    if (text != null) n.textContent = text;
    return n;
  }

  function dialog() {
    var d = document.getElementById("genre-dialog");
    if (!d) {
      d = el("dialog", { id: "genre-dialog", "aria-labelledby": "genre-dialog-title" });
      document.body.appendChild(d);
      d.addEventListener("close", function () { if (d._opener) d._opener.focus(); });
      d.addEventListener("click", function (e) { if (e.target === d) d.close(); });
    }
    return d;
  }

  function openGroup(g, opener) {
    var d = dialog(), token = {};
    d._token = token;
    d.textContent = "";
    var head = el("header"), h = el("h2", { id: "genre-dialog-title" }, g.name);
    var x = el("button", { type: "button", "class": "gb-close", "aria-label": "Close " + g.name }, "\u00d7");
    x.addEventListener("click", function () { d.close(); });
    head.append(h, x);
    var ul = el("ul"), status = el("p", { "class": "gb-status", role: "status" }, "Loading channels\u2026");
    d.append(head, status, ul);
    d._opener = opener;
    if (!d.open) d.showModal();
    x.focus();
    loadChannels().then(function () {
      var list = channels.filter(function (c) { return c.num >= g.start && c.num < g.end; });
      return loadNow(list).then(function () { return list; });
    }).then(function (list) {
      if (d._token !== token) return;   // another genre was opened meanwhile
      h.textContent = g.name + " (" + list.length + ")";
      status.textContent = list.length ? "" : "No channels in this group right now.";
      if (!list.length) return;
      status.remove();
      list.forEach(function (c) {
        var li = el("li"), a = el("a", { href: "#/details?id=" + c.id + "&serverId=" + c.server });
        a.addEventListener("click", function () { d.close(); });
        if (c.img) a.appendChild(el("img", { src: "/Items/" + c.id + "/Images/Primary?maxHeight=72&quality=80&tag=" + c.img,
                                              alt: "", loading: "lazy", decoding: "async", width: "64", height: "36" }));
        a.appendChild(el("span", { "class": "gb-num" }, String(c.num)));
        var t = el("span", { "class": "gb-text" });
        t.appendChild(document.createTextNode(c.name));
        if (c.now) t.appendChild(el("span", { "class": "gb-now" }, "Now: " + c.now));
        a.appendChild(t);
        li.appendChild(a);
        ul.appendChild(li);
      });
      var first = ul.querySelector("a"); if (first) first.focus();
    }).catch(function () {
      if (d._token === token) status.textContent = "Unable to load channels. Close this and try again.";
    });
  }

  function onLiveTv() { return /^#\/livetv/i.test(location.hash) || /livetv/i.test(location.pathname); }

  function place() {
    var bar = document.getElementById(BAR_ID);
    if (!onLiveTv()) { if (bar) bar.remove(); return; }
    var page = document.querySelector(".page:not(.hide)");
    if (!page) return;
    if (bar && page.contains(bar)) return;
    loadGroups().then(function () {
      if (!onLiveTv()) return;
      var page2 = document.querySelector(".page:not(.hide)");
      if (!page2 || page2.querySelector("#" + BAR_ID)) return;
      var old = document.getElementById(BAR_ID);
      if (old) old.remove();
      css();
      var nav = el("nav", { id: BAR_ID, "aria-label": "Channel genres" });
      groups.forEach(function (g) {
        var b = el("button", { type: "button" }, g.name);
        b.addEventListener("click", function () { openGroup(g, b); });
        nav.appendChild(b);
      });
      var tabs = page2.querySelector(".tabContent:not(.hide)") || page2.firstElementChild;
      (tabs && tabs.parentNode === page2 ? page2 : page2).insertBefore(nav, tabs && tabs.parentNode === page2
        ? tabs : page2.firstChild);
    }).catch(function () { /* not signed in yet or no groups file: try again on the next route change */ });
  }

  window.addEventListener("hashchange", function () { setTimeout(place, 300); });
  document.addEventListener("viewshow", function () { setTimeout(place, 50); });
  setTimeout(place, 1500);
})();
