// hook.js (runs as part of the page): makes every file box announce itself with a normal click, so upload.js can offer the menu first.
// Some sites build a file box that is never on the page, or open it with showPicker(); neither would be seen otherwise. It reads nothing.
(() => {
  const P = HTMLInputElement.prototype, click = P.click, isFile = e => e instanceof HTMLInputElement && e.type === "file";
  const seat = e => { if (!e.isConnected) { e.style.display = "none"; document.documentElement.append(e); } };
  P.click = function () { if (isFile(this)) seat(this); return click.call(this); };
  const show = P.showPicker; if (show) P.showPicker = function () { if (!isFile(this)) return show.call(this); seat(this); return click.call(this); };
})();
