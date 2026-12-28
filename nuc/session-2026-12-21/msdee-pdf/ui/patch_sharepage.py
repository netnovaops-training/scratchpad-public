"""12-21 AFK: scan box + print list use the share page (pdShareSheet in find.js). Run on msdee; idempotent."""
from pathlib import Path
h = Path("static/index.html"); s = h.read_text()
if "pdShareSheet" not in s:
    i = s.index("$('#scanshare').onclick = async () => {"); j = s.index("\n};\n", i) + 4
    s = s[:i] + "$('#scanshare').onclick = () => window.pdShareSheet({kind: 'item', ref: SC.id, title: 'Scan ' + new Date().toLocaleDateString(), fileUrl: '/api/file/' + SC.id});\n" + s[j:]
s = s.replace('<button class="go sendto" id="scansend">&#128156; Send to <span class="othername">Jason</span></button>', "")
s = s.replace('<button class="go" id="scanmail">&#9993; Email it to me</button>', "")
s = s.replace("$('#scansend').onclick = e => sendTo('item', SC.id, 1, e.currentTarget);\n", "")
i = s.find("$('#scanmail').onclick")
if i >= 0:
    j = s.index("\n};\n", i) + 4; s = s[:i] + s[j:]
s = s.replace("const m = $('#scanmail'); if (m) { m.disabled = false; m.innerHTML = '&#9993; Email it to me'; } ", "")
s = s.replace("$('#scanshare').innerHTML = '&#128228; Share';", "")
s = s.replace('· <button class="link sendto">&#128156; Send to <span class="othername">${esc(OTHER)}</span></button>',
              '· <button class="link sharepg">&#128228; Share</button>')
s = s.replace("""  const b = e.target.closest('.sendto'); if (!b) return;
  e.stopPropagation(); sendTo('item', b.closest('.item').dataset.id, 1, b);""", """  const b = e.target.closest('.sharepg'); if (!b) return;
  e.stopPropagation(); const c = b.closest('.item');
  window.pdShareSheet({kind: 'item', ref: c.dataset.id, title: c.querySelector('h3').firstChild.textContent, fileUrl: '/api/file/' + c.dataset.id});""")
h.write_text(s)
print("scanmail:", s.count("scanmail"), "scansend:", s.count("scansend"), "sharepg:", s.count("sharepg"), "sheet:", s.count("pdShareSheet"))
