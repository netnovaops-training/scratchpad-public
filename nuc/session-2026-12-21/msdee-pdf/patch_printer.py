"""12-21 (ticket 1413 / printer firmware): wire printer_admin.py + read toner/errors from the printer itself.
Run in ~/print-dammit. Idempotent. Backups in ~/archive-pd/2026-12-21/pre-printer/."""
from pathlib import Path
app = Path("app.py"); s = app.read_text()
if "import printer_admin" not in s:
    s = s.replace("import find   # noqa: E402", "import printer_admin   # noqa: E402  Jason's printer update card (12-21)\nimport find   # noqa: E402", 1)
    old = "        if find.get(self, path):   # /find, /api/find, /api/paper/... (12-21)\n            return\n"
    assert old in s
    s = s.replace(old, old + "        if printer_admin.get(self, path, self.who()):   # /api/printer/fw, Jason only (12-21)\n            return\n", 1)
    old = '        if path.startswith("/api/scan"):'
    assert old in s
    s = s.replace(old, '''        if path == "/api/printer/fw":   # printer update card (12-21): CSRF first, Jason only inside
            if not self.writable():
                return self.send(403, {"error": "blocked"})
            try:
                body = json.loads(self.rfile.read(max(0, min(int(self.headers.get("Content-Length") or 0), 500))) or b"{}")
            except ValueError:
                return self.send(400, {"error": "bad json"})
            printer_admin.post(self, path, body if isinstance(body, dict) else {}, email)
            return
''' + old, 1)
    # toner + errors straight from the printer (CUPS only refreshes marker-levels after a job; found 12-21)
    old = '    code, out = run("ipptool", "-tv", f"ipp://localhost/printers/{PRN}", "get-printer-attributes.test")'
    assert old in s
    s = s.replace(old, '''    code, out = 1, ""
    try:   # the printer itself first (address from the host finder; the container can't resolve .local)
        ip = json.loads(Path("/papers/printer.json").read_text()).get("ip")
        if ip:
            code, out = run("ipptool", "-tv", f"ipp://{ip}/ipp/print", "get-printer-attributes.test")
    except (OSError, ValueError):
        pass
    if "printer-state (enum)" not in out:
        code, out = run("ipptool", "-tv", f"ipp://localhost/printers/{PRN}", "get-printer-attributes.test")''', 1)
    app.write_text(s)
d = Path("Dockerfile"); t = d.read_text()
if "printer_admin.py" not in t:
    d.write_text(t.replace("scan.py /app/", "scan.py printer_admin.py /app/"))
c = Path("compose.yml"); t = c.read_text()
if "printer-admin.secret" not in t:
    old = "      - /mnt/pat-usb/papers:/papers   # Find my papers"
    t = t.replace(old, "      - ./printer-admin.secret:/run/secrets/printer-admin:ro   # Brother admin pw (600, copy of Pass), 12-21\n" + old, 1)
    c.write_text(t)
h = Path("static/index.html"); t = h.read_text()
if 'id="fwcard"' not in t:
    old = '</details>\n</main>'
    assert old in t
    t = t.replace(old, '''<div id="fwcard" class="banner" hidden>
  <strong>Printer update (Jason)</strong>
  <div class="meta" id="fwver"></div>
  <div class="row"><button class="go" id="fwcheck">Check for new firmware</button><button class="go" id="fwinstall">Install update</button></div>
  <div class="meta" id="fwlog" style="white-space:pre-wrap"></div>
</div>
''' + old, 1)
    js = '''
// Printer update card (12-21): Jason only (the API says 403 to anyone else, so the card stays hidden for Mom).
async function fwLoad(){
  const r = await fetch('/api/printer/fw', {headers:H}); if (!r.ok) return;
  const s = await r.json(); $('#fwcard').hidden = false;
  $('#fwver').textContent = 'Firmware: ' + Object.entries(s.versions).map(([k,v]) => k + ' ' + v).join(', ');
  $('#fwlog').textContent = [...s.log, s.result ? 'Printer says: ' + s.result : '', s.hosts.length ? 'Hosts: ' + s.hosts.join(', ') : ''].filter(Boolean).join('\\n');
  $('#fwcheck').disabled = $('#fwinstall').disabled = s.busy;
  if (s.busy) setTimeout(fwLoad, 5000);
}
async function fwGo(action){
  if (action === 'install' && !confirm('Install the printer update now? Do not turn the printer off until it restarts.')) return;
  const r = await fetch('/api/printer/fw', {method:'POST', headers:{...H,'Content-Type':'application/json'}, body: JSON.stringify({action})});
  if (!r.ok) toast((await r.json().catch(() => ({}))).error || 'Did not start'); setTimeout(fwLoad, 1000);
}
$('#fwcheck').onclick = () => fwGo('check'); $('#fwinstall').onclick = () => fwGo('install'); fwLoad();
'''
    old = "$('#camchip').onclick = () => $('#cam').click();"
    assert old in t
    t = t.replace(old, old + js, 1)
    h.write_text(t)
print("patched")
