#!/usr/bin/env python3
"""Find Mom's Brother on her home network and keep Print Dammit pointed at it (msdee host, cron every 15 min).

Path (Jason 12-21): msdee on Wi-Fi -> her router -> Cat 6 -> printer. The printer is far from the Pi, and its IP can
change, so nothing here hard-codes an address:
  1. ippfind (mDNS, cups-ipp-utils) looks for the Brother's own _ipp._tcp and _uscan._tcp (eSCL scanner) services.
     The Pi's own shared CUPS queue (msdee.local) also answers _ipp._tcp and is skipped.
  2. Writes /mnt/pat-usb/papers/printer.json {ok, host, ip, ipp, escl, seen} for the app (the container can't do
     mDNS; it reads this file to know where to scan). Written to a temp file then renamed, so a reader never sees half.
  3. If the CUPS queue points somewhere else than the printer's current name, re-points it (lpadmin; jason is in the
     lpadmin group). The queue uses the .local name, so CUPS follows IP changes by itself.
Not found: printer.json gets ok=false and the last good address stays in it; the app already shows Mom
"Can't reach the printer" from CUPS. Tested 12-21: found MOMS-PRINTER.local 192.168.1.7, IPP 631, eSCL :80.
"""
import ipaddress
import json
import os
import socket
import subprocess
import time
from pathlib import Path

OUT = Path(os.environ.get("PRINTER_JSON", "/mnt/pat-usb/papers/printer.json"))
QUEUE = os.environ.get("PRINTER", "Brother-DCP-L2550DW")
ME = socket.gethostname().lower()


def browse(service):
    """[(name, host, port, txt)] for one mDNS service type, own host skipped."""
    fmt = "{service_name}\t{service_hostname}\t{service_port}\t{txt_ty}{txt_rs}"
    try:
        out = subprocess.run(["ippfind", "-T", "5", service, "--exec", "echo", fmt, ";"],
                             capture_output=True, text=True, timeout=20).stdout
    except (OSError, subprocess.TimeoutExpired):
        return []
    rows = [line.split("\t") for line in out.splitlines() if line.count("\t") == 3]
    return [r for r in rows if "brother" in (r[0] + r[3]).lower() and not r[1].lower().startswith(ME + ".")]


def main():
    """One discovery pass; prints one line for the cron log."""
    old = {}
    if OUT.is_file():
        try:
            old = json.loads(OUT.read_text())
        except ValueError:
            old = {}
    ipp, escl = browse("_ipp._tcp"), browse("_uscan._tcp")
    if not ipp and not escl:
        OUT.write_text(json.dumps({**old, "ok": False, "missing_since": old.get("missing_since") or int(time.time())}))
        print("printer not found on the network")
        return 1
    host = (ipp or escl)[0][1].rstrip(".")
    try:
        ip = socket.gethostbyname(host)   # nss-mdns on the host resolves .local
    except OSError:
        ip = old.get("ip", "")
    # review fix 12-21: only a private LAN address that isn't this Pi (no SSRF to loopback/Tailscale)
    own = subprocess.run(["hostname", "-I"], capture_output=True, text=True).stdout.split()
    try:
        a = ipaddress.ip_address(ip)
        if not a.is_private or a.is_loopback or ip in own or a in ipaddress.ip_network("100.64.0.0/10"):
            raise ValueError
    except ValueError:
        print(f"refusing printer address {ip!r}")
        return 1
    v = {"ok": True, "host": host, "ip": ip, "seen": int(time.time()),
         "ipp": f"ipp://{host}:{ipp[0][2]}/ipp/print" if ipp else old.get("ipp", ""),
         "escl": f"http://{ip}:{escl[0][2]}/eSCL" if escl and ip else old.get("escl", "")}
    tmp = OUT.with_suffix(".tmp")
    tmp.write_text(json.dumps(v))
    tmp.replace(OUT)
    cur = subprocess.run(["lpstat", "-v", QUEUE], capture_output=True, text=True).stdout
    if v["ipp"] and v["ipp"] not in cur:
        subprocess.run(["lpadmin", "-p", QUEUE, "-v", v["ipp"]], check=False)
        print(f"queue re-pointed to {v['ipp']}")
    print(f"printer {host} {ip} escl={'yes' if v['escl'] else 'no'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
