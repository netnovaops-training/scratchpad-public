"""beets plugin namerules (12-13, music naming fix step 2b): the music_name_rules.py artist/title rules applied to the
beets Library itself, through beets, so tag + file name (paths: format) + library.db change together.
    beet -c /config/config-import2.yaml namerules        plan only -> /config/namerules-plan.jsonl + counts
    beet -c /config/config-import2.yaml namerules -a     apply: write tags, move file to its new name, store;
                                                          undo lines (id, old path, old artist/title) -> /config/namerules-undo.jsonl
Only items whose artist/title the rules change are touched."""
import collections, importlib.util, json
from beets.plugins import BeetsPlugin
from beets.ui import Subcommand

_spec = importlib.util.spec_from_file_location("rules", "/config/music_name_rules.py")


def _fix():
    import sys
    argv, sys.argv = sys.argv, ["rules", "none"]   # the rules file only acts on plan/apply
    try:
        m = importlib.util.module_from_spec(_spec)
        _spec.loader.exec_module(m)
    finally:
        sys.argv = argv
    return m.fix


def _s(p):
    return p.decode("utf-8", "surrogateescape") if isinstance(p, bytes) else str(p)


class NameRules(BeetsPlugin):
    def commands(self):
        cmd = Subcommand("namerules", help="apply the artist/title name rules to library items")
        cmd.parser.add_option("-a", "--apply", action="store_true", default=False)

        def run(lib, opts, args):
            fix = _fix()
            plan, why_c = [], collections.Counter()
            for item in lib.items():
                r = fix(_s(item.path), item.artist, item.title)
                if r:
                    a, t, why = r
                    why_c.update(why)
                    plan.append((item, a, t))
            with open("/config/namerules-plan.jsonl", "w", encoding="utf-8") as fh:
                for item, a, t in plan:
                    fh.write(json.dumps({"id": item.id, "old": [item.artist, item.title], "new": [a, t]}, ensure_ascii=False) + "\n")
            print(f"items {len(lib.items())}, to change {len(plan)}; rules {dict(why_c)}")
            if not opts.apply:
                for item, a, t in plan[:: max(1, len(plan) // 10)][:10]:
                    print(f"  {item.artist!r} / {item.title!r} -> {a!r} / {t!r}")
                return
            done = err = 0
            with open("/config/namerules-undo.jsonl", "a", encoding="utf-8") as undo:
                for item, a, t in plan:
                    try:
                        undo.write(json.dumps({"id": item.id, "path": _s(item.path), "old": [item.artist, item.title]},
                                              ensure_ascii=False) + "\n")
                        undo.flush()
                        item.artist, item.title = a, t
                        item.try_write()
                        item.move()
                        item.store()
                        done += 1
                    except Exception as e:  # noqa: BLE001  one bad file must not stop the rest; counted below
                        err += 1
                        print("ERR", type(e).__name__, _s(item.path)[:120])
            print(f"changed {done}, errors {err}")

        cmd.func = run
        return [cmd]
