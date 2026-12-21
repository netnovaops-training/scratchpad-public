#!/usr/bin/env python3
"""admin_trim.py - cut the admin app down to People (Jason 2026-11-28: "I don't use anything but managing
accounts in the admin page ... trim a lot of that code up and delete it"; choice: keep People only).

    admin_trim.py routes <main.rs>              drop every route except People, login/logout, verify, healthz;
                                                "/" redirects to /people
    admin_trim.py remove <main.rs> NAME [NAME]  delete top-level items (fn / struct / enum / const / impl) by name,
                                                with their doc comments and attributes

Keeps the file's CRLF line endings. The old code is in D:/archive/2026-11-28/admin-before-trim and git history.
OUTCOME 2026-11-28: 36 routes + ~100 items removed, 11 templates deleted; cargo test -p admin 11 pass; sandbox: /healthz 200, login page 200, /people 401 signed out, removed pages 404; live swap healthy (rollback image ai-stack/admin:before-trim).
"""
import re
import sys

KEEP_ROUTES = ("\"/\"", "\"/people", "\"/login\"", "\"/logout\"", "\"/verify\"", "\"/healthz\"")


def load(p):
    return open(p, "rb").read().decode("utf-8").replace("\r\n", "\n")


def save(p, s):
    open(p, "wb").write(s.replace("\n", "\r\n").encode("utf-8"))


def routes(p):
    s = load(p)
    out, dropped = [], 0
    for line in s.split("\n"):
        m = re.match(r'^\s+\.route\(("[^"]+")', line)
        if m and not m.group(1).startswith(KEEP_ROUTES):
            dropped += 1
            continue
        out.append(line)
    s = "\n".join(out)
    old = "        Some(_) => render_dashboard(&state, &base).await,\n"
    assert s.count(old) == 1, "index body changed"
    s = s.replace(old, "        // 2026-11-28: the admin is People only now; the old dashboard and its tools are archived.\n"
                       "        Some(_) => Redirect::to(&format!(\"{base}/people\")).into_response(),\n")
    save(p, s)
    print(f"routes dropped: {dropped}")


def remove(p, names):
    lines = load(p).split("\n")
    head = re.compile(r"^(pub(\(crate\))? )?(async )?(fn|struct|enum|const|static|type) (\w+)|^impl(<[^>]*>)? (\w+)")
    gone = []
    i = 0
    out = []
    while i < len(lines):
        m = head.match(lines[i])
        name = (m.group(5) or m.group(7)) if m else None
        if name in names:
            # pull back the doc comments / attributes already copied
            while out and (out[-1].startswith("///") or out[-1].startswith("#[") or out[-1].startswith("//")):
                out.pop()
            j = i
            if lines[i].rstrip().endswith(";"):
                pass                                     # one-line const / type
            else:
                while lines[j] not in ("}", "};") and not (j > i and lines[j].startswith("}")):
                    j += 1
            i = j + 1
            if i < len(lines) and lines[i] == "":
                i += 1
            gone.append(name)
            continue
        out.append(lines[i])
        i += 1
    save(p, "\n".join(out))
    print("removed:", " ".join(gone), "| not found:", " ".join(sorted(set(names) - set(gone))))


if __name__ == "__main__":
    if sys.argv[1] == "routes":
        routes(sys.argv[2])
    else:
        remove(sys.argv[2], set(sys.argv[3:]))
