# HIGH-LEVEL, OUT-OF-SYSTEM WORK
import unittest
import numpy as np
from pawne_engine.cast import draw_body, read_body
from pawne_engine.story import MOTIFS


class Body(unittest.TestCase):
    def test_same_inputs_same_body_and_story_changes_it(self):
        a = draw_body("#io+", ["draw"], 2, "cycle", 5); b = draw_body("#io+", ["draw"], 2, "cycle", 5)
        c = draw_body("#io+", ["draw"], 2, "tangle", 5)
        self.assertTrue(np.array_equal(np.asarray(a), np.asarray(b))); self.assertFalse(np.array_equal(np.asarray(a), np.asarray(c)))

    def test_experience_changes_the_body_too(self):
        self.assertFalse(np.array_equal(np.asarray(draw_body("#ONE", ["observe"], 0, "hub", 1)), np.asarray(draw_body("#ONE", ["observe"], 7, "hub", 1))))

    def test_the_interpreter_reads_back_every_part_we_drew(self):
        total = found = 0
        for name, jobs in (("#io+", ["draw"]), ("#io-", ["ask"]), ("#ONE", ["observe"]), ("#ZRO", ["follow"]), ("#TRASH", ["inspect"])):
            for motif in MOTIFS:
                im = draw_body(name, jobs, 1, motif, 2); r = read_body(im)
                self.assertIsNotNone(r["rig"])
                total += im.info["parts"]; found += len(r["rig"]["parts"]) + 1
        self.assertGreaterEqual(found / total, 0.85)                          # a measurement, kept as a readout

    def test_torso_is_the_biggest_and_head_is_above_it(self):
        r = read_body(draw_body("#io-", ["ask"], 1, "branch", 4))["rig"]
        heads = [p for p in r["parts"] if p["role"] == "head"]
        self.assertEqual(len(heads), 1); self.assertLess(heads[0]["dy"], 0)
        self.assertTrue(all(p["size"] < 1.0 for p in r["parts"]))

    def test_no_job_means_no_carried_thing(self):
        a = draw_body("#io+", [], 1, "cycle", 1); b = draw_body("#io+", ["draw"], 1, "cycle", 1)
        self.assertEqual(a.info["parts"] + 1, b.info["parts"])


if __name__ == "__main__":
    unittest.main()


class TestDistinctBodies(unittest.TestCase):
    def test_cast_bodies_differ_and_stay_themselves(self):
        from pawne_engine.cast.body import distinctness, signature
        names = ["#io+", "#io-", "#ONE", "#ZRO", "#TRASH"]
        r = distinctness(names, None, 0, "branch", 1)
        self.assertEqual(r["bodies"], 5); self.assertEqual(r["identical_pairs"], 0); self.assertGreater(r["min_distance"], 0.15)
        self.assertEqual(signature("#ONE"), signature("#ONE"))                      # fixed by name alone
