/* GUARD-12-21: every print from the browser goes through pdPrint. Over 5 sheets the server answers 409 with a
   one-use token; this asks "This will print N pages. Print them?" (big buttons, No first) and only then sends the
   token back. Over 20 the server refuses with words she can read. Returns {ok, j, cancelled}. */
(() => {
  const H = {"X-Requested-With": "printdammit", "Content-Type": "application/json"};
  const d = document.createElement("dialog"); d.id = "pconfirm"; d.setAttribute("aria-labelledby", "pcq");
  d.innerHTML = `<p id="pcq"></p><div class="pcb"><button type="button" class="pcno">No, don't print</button>
    <button type="button" class="pcyes"></button></div>`;
  const css = document.createElement("style");
  css.textContent = `#pconfirm{border:3px solid var(--bolt,#6f4fb3);border-radius:var(--r-box,16px);padding:20px;max-width:min(92vw,460px);background:var(--card,#fff);color:var(--ink,#222)}
#pconfirm::backdrop{background:rgba(0,0,0,.45)}#pconfirm p{font-size:24px;font-weight:700;margin:0 0 16px;line-height:1.3}
#pconfirm .pcb{display:flex;gap:12px;flex-wrap:wrap}#pconfirm button{flex:1 1 160px;min-height:64px;font-size:20px;font-weight:700;border-radius:12px;cursor:pointer}
#pconfirm .pcno{background:var(--btn,#eee);color:var(--ink,#222);border:2px solid var(--btn-edge,#bbb)}#pconfirm .pcyes{background:var(--bolt,#6f4fb3);color:#fff;border:2px solid var(--bolt,#6f4fb3)}`;
  document.head.append(css);
  const ready = () => document.body.append(d);
  document.body ? ready() : addEventListener("DOMContentLoaded", ready);
  const ask = n => new Promise(res => {
    d.querySelector("#pcq").textContent = `This will print ${n} pages. Print them?`;
    d.querySelector(".pcyes").textContent = `Yes, print ${n} pages`;
    d.querySelector(".pcno").onclick = () => { d.close(); res(false); };
    d.querySelector(".pcyes").onclick = () => { d.close(); res(true); };
    d.oncancel = () => res(false);
    d.showModal(); d.querySelector(".pcno").focus();
  });
  window.pdPrint = async (url, body) => {
    let r = await fetch(url, {method: "POST", headers: H, body: JSON.stringify(body)}).catch(() => null);
    let j = r ? await r.json().catch(() => ({})) : {error: "No connection. Nothing printed."};
    if (r && r.status === 409 && j.need_confirm) {
      if (!await ask(j.sheets)) return {ok: false, cancelled: true, j: {error: "Nothing printed."}};
      r = await fetch(url, {method: "POST", headers: H, body: JSON.stringify({...body, confirm: j.token})}).catch(() => null);
      j = r ? await r.json().catch(() => ({})) : {error: "No connection. Nothing printed."};
    }
    if (j.already_sent) j.note = "Already sent. It's printing.";
    return {ok: !!(r && r.ok), j};
  };
})();
