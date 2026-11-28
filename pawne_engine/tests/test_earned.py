# HIGH-LEVEL, OUT-OF-SYSTEM WORK
"""A worker earns its axes; the ones it has not earned are there, it just cannot tell them apart."""
import unittest

from pawne_engine.queues.earned import DEFAULT, RULES, axes_at, earned, summary


def record(events):
    return {"events": events}


class Earning(unittest.TestCase):
    def test_nothing_earned_is_the_flat_page(self):
        self.assertEqual(axes_at([], 0.0), 0)
        self.assertEqual(axes_at([], 9999.0), 0)

    def test_one_axis_for_each_distinct_piece_read(self):
        ev = [{"t": 1.0, "event": "art read", "worker": "#A", "art": "p1"},
              {"t": 2.0, "event": "art read", "worker": "#A", "art": "p2"},
              {"t": 3.0, "event": "art read", "worker": "#A", "art": "p1"}]      # the same piece again earns nothing
        steps = earned(record(ev))["#A"]
        self.assertEqual([n for _, n in steps], [1, 2])
        self.assertEqual(axes_at(steps, 0.5), 0, "before it has read anything it is flat")
        self.assertEqual(axes_at(steps, 1.0), 1)
        self.assertEqual(axes_at(steps, 2.5), 2)
        self.assertEqual(axes_at(steps, 1000.0), 2, "what is earned is kept")

    def test_reading_and_opening_are_different_axes(self):
        ev = [{"t": 1.0, "event": "art read", "worker": "#A", "art": "x"},
              {"t": 2.0, "event": "interpretation opened", "worker": "#A", "item": "x"}]
        self.assertEqual(axes_at(earned(record(ev))["#A"], 5.0), 2)

    def test_each_worker_earns_only_its_own(self):
        ev = [{"t": 1.0, "event": "art read", "worker": "#A", "art": "p1"},
              {"t": 2.0, "event": "art read", "worker": "#B", "art": "p1"},
              {"t": 3.0, "event": "art read", "worker": "#A", "art": "p2"}]
        c = earned(record(ev))
        self.assertEqual(axes_at(c["#A"], 9.0), 2)
        self.assertEqual(axes_at(c["#B"], 9.0), 1, "reading the same piece earns the other worker nothing")

    def test_the_rule_can_be_chosen(self):
        ev = [{"t": 1.0, "event": "art read", "worker": "#A", "art": "p1"},
              {"t": 2.0, "event": "interpretation opened", "worker": "#A", "item": "i1"},
              {"t": 3.0, "event": "machine", "worker": "#A", "machine_did": "new axis", "segment": ["road", 0, 1]}]
        self.assertEqual(axes_at(earned(record(ev), ("read",))["#A"], 9.0), 1)
        self.assertEqual(axes_at(earned(record(ev), ("open",))["#A"], 9.0), 1)
        self.assertEqual(axes_at(earned(record(ev), ("axis",))["#A"], 9.0), 1)
        self.assertEqual(axes_at(earned(record(ev), DEFAULT)["#A"], 9.0), 2, "the owner's rule is read and open")
        self.assertEqual(sorted(RULES), ["axis", "open", "read"])

    def test_events_with_no_worker_are_ignored(self):
        ev = [{"t": 1.0, "event": "art read", "art": "p1"},
              {"t": 2.0, "event": "art read", "worker": "#A", "art": None}]
        self.assertEqual(earned(record(ev)), {})

    def test_summary_counts_the_screens_two(self):
        ev = [{"t": 1.0, "event": "art read", "worker": "#A", "art": "p1"}]
        row = summary(record(ev))[0]
        self.assertEqual((row["worker"], row["earned"], row["axes"]), ("#A", 1, 2 + 1))
        self.assertEqual(row["last_at"], 1.0)


class AgainstTheRealRun(unittest.TestCase):
    """The collider record is a project file, not a fixture, so this only runs where it is."""

    def setUp(self):
        import json
        from pathlib import Path
        p = Path(__file__).resolve().parents[2] / "projects/collider/queue_run/record.json"
        if not p.is_file():
            self.skipTest("the collider record is not here")
        self.rec = json.loads(p.read_text(encoding="utf-8"))

    def test_the_five_diverge_and_none_starts_with_any(self):
        c = earned(self.rec)
        ends = {w: axes_at(s, self.rec["seconds"]) for w, s in c.items()}
        for w, steps in c.items():
            self.assertEqual(axes_at(steps, -1.0), 0, "%s must begin flat" % w)
        self.assertGreater(max(ends.values()), 3 * min(ends.values()),
                           "the point of earning is that they do not end up alike: %s" % ends)


if __name__ == "__main__":
    unittest.main()
