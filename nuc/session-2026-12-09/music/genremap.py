"""beets plugin genremap (12-13, music naming fix step 5; Jason: "Broad + one style").
Rewrites each Library item's genres (a list in beets 2.x) with genre_map.gmap(): [Broad, Style] or [Broad];
noise/unknown genres become empty so a later lookup can fill them. Only items whose genre changes are written.
    beet -c /config/config-import2.yaml genremap        plan only -> counts + samples
    beet -c /config/config-import2.yaml genremap -a     apply; undo lines (id, path, old genre) -> /config/genremap-undo.jsonl"""
import collections, importlib.util, json
from beets.plugins import BeetsPlugin
from beets.ui import Subcommand

_spec = importlib.util.spec_from_file_location("genre_map", "/config/genre_map.py")
_gm = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_gm)


def _s(p):
    return p.decode("utf-8", "surrogateescape") if isinstance(p, bytes) else str(p)


class GenreMap(BeetsPlugin):
    def commands(self):
        cmd = Subcommand("genremap", help="map genres to broad + one style")
        cmd.parser.add_option("-a", "--apply", action="store_true", default=False)

        def run(lib, opts, args):
            plan, broad = [], collections.Counter()
            items = list(lib.items())
            for item in items:
                old = list(item.genres or [])
                b, st = _gm.gmap(" ".join(old))
                new = [x for x in (b, st) if x]
                broad[b or "(blank)"] += 1
                if new != old:
                    plan.append((item, new))
            print(f"items {len(items)}, to change {len(plan)}; after: {dict(broad.most_common())}")
            if not opts.apply:
                for item, new in plan[:: max(1, len(plan) // 12)][:12]:
                    print(f"  {item.genres!r} -> {new!r}")
                return
            done = err = 0
            with open("/config/genremap-undo.jsonl", "a", encoding="utf-8") as undo:
                for item, new in plan:
                    try:
                        undo.write(json.dumps({"id": item.id, "path": _s(item.path), "old": list(item.genres or [])}, ensure_ascii=False) + "\n")
                        undo.flush()
                        item.genres = new
                        item.try_write()
                        item.store()
                        done += 1
                    except Exception as e:  # noqa: BLE001  one bad file must not stop the rest; counted below
                        err += 1
                        print("ERR", type(e).__name__, _s(item.path)[:120])
            print(f"changed {done}, errors {err}")

        cmd.func = run
        return [cmd]
