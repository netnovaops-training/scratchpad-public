"""Offline tests for cal_build.py with made-up events. Run: python test_cal_build.py [module]  (default cal_build)."""
import importlib
import sys
import unittest

cb = importlib.import_module(sys.argv.pop(1) if len(sys.argv) > 1 else "cal_build")


def ev(title, date, start="", got="2027-01-01", **more):
    """A raw event as collect() returns it."""
    return {"title": title, "date": date, "start": start, "got": got, "note": got + "-x.md", "status": "confirmed", **more}


class Merge(unittest.TestCase):
    def titles(self, *events):
        return [e["title"] for e in cb.merge(list(events))]

    def test_old_date_of_a_moved_visit_is_marked_not_removed(self):
        t = self.titles(ev("Eye clinic", "2027-02-01", "09:00"),
                        ev("Eye clinic", "2027-02-08", "10:00", got="2027-01-05", status="rescheduled"))
        self.assertEqual(t, ["MOVED? Check: maybe now Feb 08 at 10:00. Eye clinic", "Eye clinic"])

    def test_nothing_is_marked_when_it_is_not_clear_which_visit_moved(self):
        move = ev("Therapy", "2027-02-20", "10:00", got="2027-01-05", status="rescheduled")
        weekly = [ev("Therapy", d, "09:00") for d in ("2027-02-01", "2027-02-08")]
        past = ev("Therapy", "2027-01-02", "09:00")
        other = ev("Dentist", "2027-02-01", "09:00")
        self.assertFalse([t for t in self.titles(*weekly, move) + self.titles(past, move) + self.titles(other, move) if "MOVED" in t])

    def test_untimed_events_join_only_when_alike(self):
        events = cb.merge([ev("Dentist visit", "2027-02-01"), ev("Food giveaway", "2027-02-01"), ev("Dentist reminder", "2027-02-01")])
        self.assertEqual(len(events), 2)
        self.assertEqual(len({cb.uid_of("mom", e) for e in events}), 2)

    def test_timed_reminders_still_become_one(self):
        self.assertEqual(len(self.titles(ev("VA Eye", "2027-02-01", "09:00"), ev("Clinic 4", "2027-02-01", "09:00"))), 1)

    def test_impossible_time_does_not_stop_the_build(self):
        self.assertEqual([cb.clock(t) for t in ("24:00", "9:75", "noon", None, "9:05", "23:59")], ["", "", "", "", "9:05", "23:59"])


if __name__ == "__main__":
    unittest.main()
