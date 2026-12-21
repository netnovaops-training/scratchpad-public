# 12-09 afk #11: #929 (declined) and #480 (duplicate) failed "no valid badges" on every wake since 12-08 20:30:
# the model answers {"badges": []} on purpose because nothing changed. Record that once in draft-none.json and
# stop asking, instead of logging a failure each retry window.
import pathlib
p = pathlib.Path.home() / "nuc-homelab/bin/ticket_draft_badges.py"
s = p.read_text()

def sub(old, new):
    global s
    assert s.count(old) == 1, old[:60]
    s = s.replace(old, new)

sub('FAILS = tb.H / "ticket-stats/draft-fail.json"\n',
    'FAILS = tb.H / "ticket-stats/draft-fail.json"\n'
    '# 12-09: tickets where the model said, with an empty list, that nothing changed (declined, duplicate). Never asked\n'
    '# again; delete the id from this file to ask again.\n'
    'NONE = tb.H / "ticket-stats/draft-none.json"\n\n\n'
    'class NothingChanged(ValueError):\n'
    '    """The model returned {"badges": []}: no outcome to badge (not a failure, not retried)."""\n\n\n'
    'def none_ids():\n'
    '    """Ticket ids recorded in NONE (a set; empty when the file is missing or broken)."""\n'
    '    try:\n'
    '        return set(json.loads(NONE.read_text()))\n'
    '    except (OSError, ValueError, TypeError):\n'
    '        return set()\n')

sub('    return tl.winding_down(t) and not tl.results(t) and bool(',
    '    if str(t["fields"].get("ID", "")) in none_ids():\n'
    '        return False\n'
    '    return tl.winding_down(t) and not tl.results(t) and bool(')

sub('    items = j.get("badges") if isinstance(j, dict) else None\n',
    '    items = j.get("badges") if isinstance(j, dict) else None\n'
    '    if items == []:\n'
    '        raise NothingChanged("model: nothing changed, no badges")\n')

sub('        except Exception as e:  # noqa: BLE001  PC off',
    '        except NothingChanged:\n'
    '            NONE.write_text(json.dumps(sorted(none_ids() | {str(tid)})))\n'
    '            failed.pop(tid, None)\n'
    '            tb.log(f"#{tid} draft badges: nothing changed (declined or duplicate), no badges; not asked again")\n'
    '        except Exception as e:  # noqa: BLE001  PC off')

p.write_text(s)
print("patched")
