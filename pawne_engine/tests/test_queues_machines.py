# HIGH-LEVEL, OUT-OF-SYSTEM WORK
import unittest
from pawne_engine.queues.machines import Town, Engine, move_for, object_levels


def places():
    return [{"name": n, "x": 100.0 * i, "y": 0.0} for i, n in enumerate(["Duck Pond", "City Hall", "Library"])]


class TestMachines(unittest.TestCase):
    def test_move_by_kind(self):                                                          # D37
        self.assertEqual([move_for(k) for k in ("bracket()", "sentence", "character", "emoji", "endpoint", "part", "joined", "dotted")],
                         ["ring", "ring", "ring", "isolate", "consume", "consume", "turn", "turn"])

    def test_turn_reads_the_name_backwards_and_point_moves_a_third(self):
        T = Town(places()); T.apply("turn", 0); self.assertEqual(T.name(0), "dnoP kcuD")
        T.apply("ring", 1); T.apply("ring", 1); self.assertAlmostEqual(T.point[2], 1 - (2 / 3) ** 2)

    def test_path_opens_one_axis_per_new_segment(self):                                   # D27
        T = Town(places()); self.assertTrue(T.open_axis(((0, 0), (1, 1)), [0, 2])); self.assertFalse(T.open_axis(((0, 0), (1, 1)), [1]))
        self.assertEqual(T.dims(), 5); self.assertEqual(T.position(2)[-1], 2.0)

    def test_engine_keeps_every_tally_unpredictable(self):                               # D34, D35, C22
        T = Town(places()); log = []; E = Engine(T, lambda *a, **k: log.append(k))
        got = [E.use("#ONE", "path", {"segment": ((k, 0), (k + 1, 0)), "place": 0})[0] for k in range(6)]
        self.assertEqual(got[0], "path"); self.assertEqual(sorted(got), sorted(["path", "object", "inside"] * 2))
        self.assertGreater(E.gap()["#ONE"], 0); self.assertTrue(all(e["believed"] == "path" for e in log))

    def test_nesting_is_height(self):                                                     # D26
        self.assertEqual(object_levels("c", {}, {"c": "b", "b": "a", "a": None}), 2)
