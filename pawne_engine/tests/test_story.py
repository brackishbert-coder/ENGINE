# HIGH-LEVEL, OUT-OF-SYSTEM WORK
import unittest
from pawne_engine.cast import load_cast, learn, DEFAULT_CAST
from pawne_engine.story import read_story, page_motif, make_script, script_events


def g(n, edges):
    return {"nodes": [{"id": f"n{i}"} for i in range(n)], "edges": [{"from": f"n{a}", "to": f"n{b}"} for a, b in edges]}


RING = g(4, [(0, 1), (1, 2), (2, 3), (3, 0)])
FORK = g(4, [(0, 1), (0, 2), (0, 3)])
LINE = g(4, [(0, 1), (1, 2), (2, 3)])
HUB = g(6, [(0, 1), (0, 2), (0, 3), (0, 4), (0, 5)])
KNOT = g(5, [(0, 1), (1, 2), (2, 0), (2, 3), (3, 4), (4, 2), (0, 3), (1, 4)])
DOTS = g(6, [])


class Story(unittest.TestCase):
    def test_motifs(self):
        got = [page_motif(x)["motif"] for x in (RING, FORK, LINE, HUB, KNOT, DOTS)]
        self.assertEqual(got, ["cycle", "branch", "chain", "hub", "tangle", "scatter"])

    def test_story_found_only_when_two_pages_say_something(self):
        self.assertTrue(read_story([RING, FORK, DOTS])["found"])
        self.assertFalse(read_story([RING, DOTS, DOTS])["found"])
        self.assertFalse(read_story([])["found"])

    def test_problem_is_the_most_tangled_page(self):
        self.assertEqual(read_story([LINE, KNOT, FORK])["problem"], 1)

    def test_script_covers_the_song_without_gaps(self):
        cast = load_cast("/nonexistent")
        sc = make_script([RING, FORK, LINE, HUB, KNOT, LINE], cast, 200.0, credits_seconds=8)
        s = sc["scenes"]
        self.assertEqual(s[0]["start"], 0); self.assertAlmostEqual(s[-1]["end"], 200.0)
        for a, b in zip(s, s[1:]):
            self.assertAlmostEqual(a["end"], b["start"])
        self.assertEqual(sc["source"], "structures"); self.assertEqual([x["beat"] for x in s].count("problem"), 1)

    def test_default_script_when_no_story(self):
        sc = make_script([], load_cast("/nonexistent"), 120.0)
        self.assertEqual(sc["source"], "default Pawn-E script"); self.assertFalse(sc["story_found"])
        self.assertEqual(len(sc["scenes"]), 9)

    def test_scene_changes_snap_to_the_music(self):
        cast = load_cast("/nonexistent")
        plain = make_script([RING, FORK, LINE], cast, 200.0)
        edge = plain["scenes"][2]["start"] + 3.0
        snapped = make_script([RING, FORK, LINE], cast, 200.0, sections=[edge])
        self.assertAlmostEqual(snapped["scenes"][2]["start"], edge)

    def test_hand_fill_wins_and_bad_fills_are_refused(self):
        cast = load_cast("/nonexistent")
        sc = make_script([RING, FORK], cast, 150.0, fill={1: {"place": "my own place", "caption": "hello"}})
        self.assertEqual(sc["scenes"][1]["place"], "my own place"); self.assertEqual(sc["scenes"][1]["caption"], "hello")
        with self.assertRaises(ValueError): make_script([RING], cast, 150.0, fill={99: {"place": "x"}})
        with self.assertRaises(ValueError): make_script([RING], cast, 10.0)

    def test_credits_names_come_only_from_the_caller(self):
        cast = load_cast("/nonexistent")
        self.assertEqual(make_script([RING, FORK], cast, 100.0)["scenes"][-1]["credits"], [])
        self.assertEqual(make_script([RING, FORK], cast, 100.0, credits=["A", "B"])["scenes"][-1]["credits"], ["A", "B"])

    def test_same_inputs_same_script(self):
        cast = load_cast("/nonexistent")
        self.assertEqual(make_script([RING, FORK, LINE], cast, 150.0, seed=3), make_script([RING, FORK, LINE], cast, 150.0, seed=3))

    def test_events_feed_the_cast_and_a_job_goes_well_in_its_own_place(self):
        cast = load_cast("/nonexistent")
        sc = make_script([RING, FORK, LINE, HUB], cast, 200.0)
        ev = script_events(sc, cast)
        self.assertTrue(any(e.get("result") == 1 and e["job"] == "draw" for e in ev["#io+"]))
        r = learn(cast["#io+"], ev["#io+"], 2)
        self.assertEqual(r.films, 1); self.assertTrue(r.places)
        self.assertTrue(all(isinstance(learn(cast[n], ev[n], 1).films, int) for n in DEFAULT_CAST))


if __name__ == "__main__":
    unittest.main()
