"""t1034_patch.py - apply the T1034 fix to an album.py given as argv[1] (a copy; never the live file directly)."""
import sys
from pathlib import Path

p = Path(sys.argv[1])
s = p.read_text(encoding="utf-8")

OLD_DECL = "_aliases: dict = {}                                       # stream alias -> {aid, gid, sid, rb_hash, k2, expires, used}\n"
NEW_DECL = OLD_DECL + (
    "# T1034 (2026-11-27): the event loop, saved by grant_stream (always on the loop) when it makes an alias. Every\n"
    "# alias is made there, so whenever _end_aliases has an alias to end, this is set. Before: the sweep thread\n"
    "# (app._sweeper runs album.sweep in asyncio.to_thread) had no loop, so an ended share's stream ran on to\n"
    "# the 600 s reaper cap.\n"
    "_LOOP: asyncio.AbstractEventLoop | None = None\n"
)

OLD_END = '''            try:
                task = asyncio.get_running_loop().create_task(core.rb_end_item(k, "album-end"))
            except RuntimeError:                       # no loop here (a thread): the reaper ends it within its cap
                continue
            core._rb_bg.add(task)
            task.add_done_callback(core._rb_bg.discard)
'''
NEW_END = '''            try:
                asyncio.get_running_loop()
            except RuntimeError:
                # A thread (the sweep): hand the end to the loop thread, because core._rb_sessions is not
                # thread-safe. No lock risk: rb_ended returns at once since the alias is already popped above.
                # Tested 2026-11-27 (test_t1034.py): sweep thread ends the stream with "album-end" at once.
                if _LOOP is not None and not _LOOP.is_closed():
                    _LOOP.call_soon_threadsafe(_spawn_end, k)
                continue                               # no loop saved (no alias was ever made): nothing to end
            _spawn_end(k)


def _spawn_end(k: str) -> None:
    """Start core.rb_end_item(k, "album-end") as a task on the running loop, kept referenced in core._rb_bg."""
    task = asyncio.get_running_loop().create_task(core.rb_end_item(k, "album-end"))
    core._rb_bg.add(task)
    task.add_done_callback(core._rb_bg.discard)
'''

OLD_MAKE = "        alias = secrets.token_urlsafe(16)\n        rb = secrets.token_urlsafe(32)\n        _aliases[alias] = {"
NEW_MAKE = ("        global _LOOP\n        _LOOP = asyncio.get_running_loop()             # T1034: lets the sweep thread end this stream\n"
            + OLD_MAKE)

for old, new in ((OLD_DECL, NEW_DECL), (OLD_END, NEW_END), (OLD_MAKE, NEW_MAKE)):
    if s.count(old) != 1:
        sys.exit("FAIL: anchor found %d times: %r" % (s.count(old), old[:60]))
    s = s.replace(old, new)
p.write_text(s, encoding="utf-8")
print("patched", p)
