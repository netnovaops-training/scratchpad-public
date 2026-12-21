"""tests_r7.py - 12-08 part 4/8: shoot_preview.py mock server takes the three beta POSTs and checks the real writes
(answer with stem, 409 keeps the text, note with kind, new ticket opens, filters remembered across a reload)."""
import pathlib, sys
p = pathlib.Path(sys.argv[1]) / "shoot_preview.py"
s = p.read_text(encoding="utf-8")
def sub(a, b):
    global s
    assert s.count(a) == 1, a[:60]; s = s.replace(a, b)
sub('''    def do_GET(self):
        """API paths as the page asks for them''', '''    def do_POST(self):
        """Part 4/8 writes: recorded in POSTS; text 'force-409' answers 409 like a stale page; new ticket -> No. 1071."""
        n = int(self.headers.get("Content-Length") or 0)
        body = json.loads(self.rfile.read(n) or b"{}")
        path = self.path.split("?")[0]
        POSTS.append((path, body))
        if body.get("text") == "force-409":
            return self._send(409, b'{"error":"the questions on this ticket changed; reload it and answer again"}', "application/json")
        if path == "/api/new":
            return self._send(200, b'{"id":"1071","name":"x"}', "application/json")
        if re.fullmatch(r"/api/ticket/\d+/(answer|note)", path):
            return self._send(200, b'{"ok":true}', "application/json")
        return self._send(404, b'{"error":"not found"}', "application/json")

    def do_GET(self):
        """API paths as the page asks for them''')
sub('''SRV = http.server.ThreadingHTTPServer(''', '''POSTS = []   # (path, body) of every POST the page sent (part 4/8)
SRV = http.server.ThreadingHTTPServer(''')
sub('''            check(f"{tag}: no console errors", not errs, "; ".join(errs[:3]))
            rows.append(row)''', '''            # ---- part 4/8 (12-08): real writes against the mock API
            POSTS.clear()
            pg.evaluate("location.hash='t/1071'")
            pg.wait_for_timeout(700)
            pg.fill("#a0", "force-409")
            pg.click("[data-answer='0']")
            pg.wait_for_timeout(500)
            check(f"{tag}: a refused answer keeps the text and says why", pg.input_value("#a0") == "force-409"
                  and "Not saved" in pg.inner_text("#toast") and pg.is_enabled("[data-answer='0']"), pg.inner_text("#toast"))
            pg.fill("#a0", "Logged in at the bank page")
            pg.click("[data-answer='0']")
            pg.wait_for_timeout(700)
            pa = [b for u, b in POSTS if u == "/api/ticket/1071/answer"]
            check(f"{tag}: answer POST sends q, text and the question stem", pa and pa[-1].get("q") == 0
                  and pa[-1].get("text") == "Logged in at the bank page" and pa[-1].get("stem", "").startswith("Broadview"), pa[-1:])
            check(f"{tag}: saved answer says so", "Answer saved" in pg.inner_text("#toast"), pg.inner_text("#toast"))
            pg.click("[data-nk=security]")
            pg.fill("#note", "Checked the SimpleFIN token")
            pg.click("[data-note]")
            pg.wait_for_timeout(700)
            pn = [b for u, b in POSTS if u == "/api/ticket/1071/note"]
            check(f"{tag}: note POST sends text + kind", pn and pn[-1] == {"text": "Checked the SimpleFIN token", "kind": "security"}, pn[-1:])
            pg.click("[data-close]")
            pg.wait_for_timeout(300)
            pg.click("#newb")
            pg.fill("#n-title", "Test ticket from the page")
            pg.select_option("#n-pri", index=1)
            pg.click("[data-create]")
            pg.wait_for_timeout(1200)
            pw = [b for u, b in POSTS if u == "/api/new"]
            check(f"{tag}: New ticket POSTs title + P1 and opens it", pw and pw[-1].get("title") == "Test ticket from the page"
                  and pw[-1].get("pri") == "P1" and pg.evaluate("location.hash") == "#t/1071", (pw[-1:], pg.evaluate("location.hash")))
            pg.click("[data-close]")
            pg.wait_for_timeout(300)
            pg.click("[data-tab=Blocked]")
            pg.reload()
            pg.wait_for_timeout(1200)
            check(f"{tag}: filters remembered after a reload (Blocked tab)", pg.get_attribute("[data-tab=Blocked]", "aria-pressed") == "true")
            pg.click("[data-tab=Open]")
            check(f"{tag}: no console errors", not errs, "; ".join(errs[:3]))
            rows.append(row)''')
p.write_text(s, encoding="utf-8", newline="\n")
print("ok")
