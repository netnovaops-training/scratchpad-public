# 12-09 afk: /home "Up next" card was blank ("unknown") since the ticket move on 12-01: todo_summary() read
# ~/nuc-homelab/TODO-ALL.md, which no longer exists (FileNotFoundError, checked 12-09). Read the ticket files.
import pathlib, shutil
H = pathlib.Path.home()
p, tp = H / "learning-src/home_v2.py", H / "learning-src/test_home_v2.py"
s, ts = p.read_text(), tp.read_text()

old = s[s.index("def todo_summary():"):s.index("def role_of(p):")]
new = '''def todo_summary():
    """Owner only: open count, P1 count, and the work order (titles only) from the ticket files.

    12-09: WAS a parse of ~/nuc-homelab/TODO-ALL.md (T-numbers), retired 12-01; the card showed "unknown" since.
    Now: tickets_lib (one file per ticket). The work order = the index's "Now" list (In Progress, Next, Closing),
    else tickets_lib.next_ticket() (the same pick as `tickets.py next`)."""
    if TICKETS_BIN not in sys.path:
        sys.path.insert(0, TICKETS_BIN)
    import tickets_lib as tl
    open_t = tl.all_tickets()
    rank = {"In Progress": 0, "Closing": 1, "Next": 2}
    now = sorted((t for t in open_t if t["fields"].get("Status") in rank),
                 key=lambda t: (rank[t["fields"]["Status"]], t["name"]))
    if not now:
        nxt = tl.next_ticket()
        now = [nxt] if nxt else []
    first = []
    for t in now[:4]:
        f = t["fields"]
        title = (f.get("Title") or t["name"]).strip()
        no = str(f.get("ID", "")).strip()
        first.append({"label": f"#{no}" if no else t["name"][:2],
                      "detail": title if len(title) <= 96 else title[:95].rstrip() + "…",
                      "href": f"/tickets/#t/{no}" if no.isdigit() else "/tickets/"})
    return {"open": len(open_t), "p1": sum(t["name"].startswith("P1") for t in open_t), "first": first}


'''
s = s.replace(old, new)
o2 = 'TODO = Path.home() / "nuc-homelab/TODO-ALL.md"\n'
assert s.count(o2) == 1
s = s.replace(o2, 'TICKETS_BIN = str(Path.home() / "nuc-homelab/bin")   # 12-09: tickets_lib (WAS TODO = .../TODO-ALL.md, retired 12-01)\n')
assert "TODO." not in s.replace("TODO.md", ""), "TODO still used"

old_t = 'if __name__ == "__main__":'
assert ts.count(old_t) == 1
new_t = '''class UpNext(unittest.TestCase):
    """12-09: the Up next card reads the ticket files (WAS TODO-ALL.md, gone since 12-01: card was blank)."""

    def run_with(self, tickets, nxt=None):
        import types
        fake = types.SimpleNamespace(all_tickets=lambda closed=False: tickets, next_ticket=lambda skip=(): nxt)
        with mock.patch.dict(sys.modules, {"tickets_lib": fake}):
            return home_v2.todo_summary()

    @staticmethod
    def t(name, status, no, title="A ticket"):
        return {"name": name, "fields": {"Status": status, "ID": no, "Title": title}}

    def test_now_list_in_work_order(self):
        r = self.run_with([self.t("P2-UI-a", "Open", "5"), self.t("P1-SEC-b", "Next", "7", "Lock the door"),
                           self.t("P3-OPS-c", "In Progress", "9", "x" * 120)])
        self.assertEqual((r["open"], r["p1"]), (3, 1))
        self.assertEqual([i["label"] for i in r["first"]], ["#9", "#7"])
        self.assertEqual(r["first"][1], {"label": "#7", "detail": "Lock the door", "href": "/tickets/#t/7"})
        self.assertLessEqual(len(r["first"][0]["detail"]), 96)

    def test_nothing_marked_falls_back_to_next(self):
        a = self.t("P1-NET-z", "Open", "3", "Fix the relay")
        r = self.run_with([a], nxt=a)
        self.assertEqual([i["detail"] for i in r["first"]], ["Fix the relay"])
        self.assertEqual(self.run_with([])["first"], [])


if __name__ == "__main__":'''
ts = ts.replace(old_t, new_t)
for f in (p, tp):
    shutil.copy2(f, str(f) + ".bak-upnext-20261209")
p.write_text(s); tp.write_text(ts)
print("patched")
