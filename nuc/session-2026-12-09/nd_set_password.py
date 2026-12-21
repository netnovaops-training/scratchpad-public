#!/usr/bin/env python3
"""Set a Navidrome user's password without showing it (Pi, 12-11).
`navidrome user edit --set-password` reads only from a terminal ("inappropriate ioctl" when piped),
so this runs it in a pseudo-terminal and types the password, read from stdin, at each prompt.
Usage: <password on stdin> | python3 nd_set_password.py USERNAME
Prints only Navidrome's non-prompt lines, with long tokens redacted."""
import os, pty, re, select, sys, time

user = sys.argv[1]
pw = re.sub(r"[^A-Za-z0-9]", "", sys.stdin.read())
if len(pw) < 16:
    sys.exit("password too short or missing")
pid, fd = pty.fork()
if pid == 0:
    os.execvp("docker", ["docker", "exec", "-it", "navidrome", "/app/navidrome", "user", "edit", "-u", user,
                         "--set-password", "--datafolder", "/data", "-n"])
out, sent, end = b"", 0, time.time() + 60
while time.time() < end:
    r, _, _ = select.select([fd], [], [], 1)
    if not r:
        continue
    try:
        chunk = os.read(fd, 4096)
    except OSError:
        break
    if not chunk:
        break
    out += chunk
    if out.lower().count(b"password") > sent and sent < 2:   # one answer per prompt (new + confirm)
        time.sleep(0.3)
        os.write(fd, pw.encode() + b"\r")
        sent += 1
_, status = os.waitpid(pid, 0)
text = out.decode(errors="replace").replace(pw, "[REDACTED]")
print(re.sub(r"[A-Za-z0-9]{20,}", "[REDACTED]", text)[-600:])
print("answers sent:", sent, "exit:", os.waitstatus_to_exitcode(status))
