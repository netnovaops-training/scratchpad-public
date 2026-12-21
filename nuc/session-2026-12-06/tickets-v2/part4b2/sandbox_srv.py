"""sandbox_srv.py - run the patched todo_api + case_page on 127.0.0.1:8799 against a COPY of the tickets
(TICKETS_REPO=/tmp/tsb/repo) and /tmp/tsb/pics, with Caddy's handle_path /todo prefix strip imitated. Test only."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)                                            # patched case_page / todo_api first
sys.path.append(os.path.expanduser("~/learning-src"))              # the rest (done_page, progress_page ...)
import pathlib  # noqa: E402
import case_page  # noqa: E402
import todo_api  # noqa: E402

case_page.PICS = pathlib.Path("/tmp/tsb/pics")
assert todo_api.case_page is case_page


class H(todo_api.H):
    def _strip(self):
        if self.path.startswith("/todo/"):
            self.path = self.path[5:]

    def do_GET(self):
        self._strip()
        super().do_GET()

    def do_POST(self):
        self._strip()
        super().do_POST()


todo_api.ThreadingHTTPServer(("127.0.0.1", 8799), H).serve_forever()
