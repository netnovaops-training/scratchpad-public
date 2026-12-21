// ivy-pond beta approvals: ticks are saved in this browser; the bar shows the numbers to hand to Claude
const KEY = "lilyBetaApproved", sum = document.querySelector(".sum span");
const saved = new Set(JSON.parse(localStorage.getItem(KEY) || "[]"));
const boxes = [...document.querySelectorAll("input[data-n]")];
function show() {
  const on = boxes.filter(b => b.checked).map(b => b.dataset.n);
  localStorage.setItem(KEY, JSON.stringify(on));
  sum.textContent = on.length ? on.join(", ") : "none yet";
}
for (const b of boxes) { b.checked = saved.has(b.dataset.n); b.addEventListener("change", show); }
show();
