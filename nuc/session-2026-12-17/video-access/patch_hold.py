"""2026-12-17 Jason (video access design): a non-private person's adult/private video link is HELD for Jason
(pending/<person>/video, same folder pattern as torrent._hold), not refused and never downloaded."""
import pathlib
p = pathlib.Path("share.py"); s = p.read_text()
old = '''                if priv and email not in _PRIV:
                    row = {"name": link, "status": "refused", "why": "private videos are not switched on for this account"}'''
assert s.count(old) == 1
new = '''                if priv and email not in _PRIV:
                    # 2026-12-17 Jason: "Hold for Jason" instead of refusing; nothing is downloaded.
                    import time as _tm, portal as _po, torrent as _t
                    _d = _t.PENDING / (_po.WHO.get(email) or "unassigned") / "video"
                    _d.mkdir(parents=True, exist_ok=True)
                    (_d / f"{_tm.strftime('%Y%m%d-%H%M%S')}-link.txt").write_text(safe + "\\n")
                    row = {"name": link, "status": "held", "kind": "video",
                           "why": "Sent to Jason for review; nothing was downloaded."}'''
s = s.replace(old, new, 1)
p.write_text(s); print("ok")
