# HIGH-LEVEL, OUT-OF-SYSTEM WORK
import tempfile, unittest
from pathlib import Path
from pawne_engine.cast import DEFAULT_CAST, new_report, read_report, write_report, load_cast, save_cast, learn


class Cast(unittest.TestCase):
    def test_five_defaults_with_the_jobs_wes_named(self):
        self.assertEqual(set(DEFAULT_CAST), {"#io+", "#io-", "#ONE", "#ZRO", "#TRASH"})
        self.assertEqual(DEFAULT_CAST["#io+"], ["draw"]); self.assertEqual(DEFAULT_CAST["#TRASH"], ["inspect", "consume"])

    def test_report_is_plain_text_and_round_trips(self):
        r = learn(new_report("#ONE"), [{"job": "observe", "result": 1, "place": "library", "met": ["#ZRO"], "note": "a quiet room"}], 3)
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "one.txt"; write_report(r, p)
            text = p.read_text()
            self.assertIn("character: #ONE", text); self.assertIn("HIGH-LEVEL, OUT-OF-SYSTEM WORK", text)
            self.assertEqual(read_report(p), r)

    def test_a_hand_edit_is_what_the_next_film_reads(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "x.txt"; write_report(new_report("#ZRO"), p)
            p.write_text(p.read_text().replace("jobs: follow", "jobs: follow, sing"))
            self.assertEqual(read_report(p).jobs, ["follow", "sing"])

    def test_bad_files_are_refused(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "bad.txt"; p.write_text("jobs: draw\n")
            with self.assertRaises(ValueError): read_report(p)
            p.write_text("character: #x\nmood: happy\n")
            with self.assertRaises(ValueError): read_report(p)

    def test_the_same_film_gives_the_same_choice(self):
        ev = [{"job": "draw", "result": -1}, {"saw": [("#ONE", "listen")]}]
        a = learn(new_report("#io+"), ev, 5); b = learn(new_report("#io+"), ev, 5)
        self.assertEqual(a, b)

    def test_nobody_is_locked_in_jobs_can_be_dropped_added_and_emptied(self):
        r = new_report("#io+")
        dropped = picked = emptied = False
        for seed in range(200):
            x = learn(r, [{"job": "draw", "result": -1}] * 3 + [{"saw": [("#ONE", "listen")]}], seed)
            dropped |= "draw" not in x.jobs; picked |= "listen" in x.jobs; emptied |= x.jobs == []
        self.assertTrue(dropped and picked and emptied)

    def test_a_job_that_goes_well_is_kept(self):
        for seed in range(50):
            x = learn(new_report("#io+"), [{"job": "draw", "result": 1}], seed)
            self.assertIn("draw", x.jobs)

    def test_history_keeps_every_change_and_the_old_report_is_untouched(self):
        r = new_report("#io+"); before = list(r.history)
        x = learn(r, [{"job": "draw", "result": -1}] * 4, 1)
        self.assertEqual(r.history, before); self.assertGreater(len(x.history), len(before))

    def test_cast_folder_starts_fresh_and_saves(self):
        with tempfile.TemporaryDirectory() as d:
            cast = load_cast(Path(d) / "none"); self.assertEqual(set(cast), set(DEFAULT_CAST))
            self.assertTrue(all(r.films == 0 for r in cast.values()))
            save_cast(cast, d); self.assertEqual(set(load_cast(d)), set(DEFAULT_CAST))


if __name__ == "__main__":
    unittest.main()


class TestFading(unittest.TestCase):
    def test_a_job_never_done_fades_and_a_job_done_well_stays(self):
        from pawne_engine.cast import Report, learn
        r = Report(name="#x", films=0, jobs=["wait", "draw"], liking={}, met=[], places=[], carried=[], history=[])
        gone = False
        for film in range(12):
            r = learn(r, [{"job": "draw", "result": 1, "place": "a place", "met": []}] * 2, seed=3)
            if "wait" not in r.jobs:
                gone = True
        self.assertTrue(gone)                                          # the job that never came up was let go
        self.assertIn("draw", r.jobs)                                  # the job that went well, again and again, stayed
        self.assertGreater(r.liking["draw"], 0)
        again = Report(name="#x", films=0, jobs=["wait", "draw"], liking={}, met=[], places=[], carried=[], history=[])
        for film in range(12):
            again = learn(again, [{"job": "draw", "result": 1, "place": "a place", "met": []}] * 2, seed=3)
        self.assertEqual(again.jobs, r.jobs)                           # the same inputs give the same character
