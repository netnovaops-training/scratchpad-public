// 2026-12-09: start Tandoor's household sign-in (see index.html). Fetching /_allauth/browser/v1/config sets the
// csrftoken cookie (checked in the container: 200 + cookie, then the POST answers 302 to the household sign-in).
// Loop guard: a second automatic try within 2 minutes shows a button instead, so a failed sign-in never spins.
(async () => {
  const f = document.getElementById("go"), btn = document.getElementById("btn"), msg = document.getElementById("msg");
  const i = location.search.indexOf("next=");
  let next = i < 0 ? "/" : decodeURIComponent(location.search.slice(i + 5));
  if (!next.startsWith("/") || next.startsWith("//") || next.startsWith("/__household")) next = "/";
  f.callback_url.value = next;
  try { await fetch("/_allauth/browser/v1/config", { credentials: "same-origin", cache: "no-store" }); } catch (e) { /* the button still works */ }
  const m = document.cookie.match(/(?:^|;\s*)csrftoken=([^;]+)/);
  f.csrfmiddlewaretoken.value = m ? decodeURIComponent(m[1]) : "";
  let last = 0;
  try { last = +sessionStorage.getItem("tandoor-signin-at") || 0; } catch (e) { /* private window */ }
  if (m && Date.now() - last > 120000) {
    try { sessionStorage.setItem("tandoor-signin-at", String(Date.now())); } catch (e) { /* private window */ }
    f.submit();
  } else {
    msg.textContent = m ? "The sign-in did not finish. Try again:" : "Tandoor is not answering right now. Try again:";
    btn.hidden = false;
  }
})();
