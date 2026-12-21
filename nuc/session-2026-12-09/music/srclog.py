"""beets plugin srclog (12-12): append "source<TAB>destination" for every file beets copies or moves into Library,
so the old folders can be retired later only where a Library copy is proven (music naming fix, step 4).
Log: /config/srclog.tsv. Enable with pluginpath: [/config/beetsplug] and plugins: ... srclog."""
from beets.plugins import BeetsPlugin


def _s(p):
    return p.decode("utf-8", "surrogateescape") if isinstance(p, bytes) else str(p)


class SrcLog(BeetsPlugin):
    def __init__(self):
        super().__init__()
        self.register_listener("item_copied", self.log)
        self.register_listener("item_moved", self.log)

    def log(self, item, source, destination):
        with open("/config/srclog.tsv", "a", encoding="utf-8", errors="surrogateescape") as fh:
            fh.write(f"{_s(source)}\t{_s(destination)}\n")
