# HIGH-LEVEL, OUT-OF-SYSTEM WORK
import unittest
from fractions import Fraction as Fr
import numpy as np
from pawne_engine.dimensions import (box_sum, step, seed, run, stack_copies, CONWAY, up, down, rule_at, lifted,
                                     live_point_count, births_by_axis, score_from_run)
from pawne_engine.music import render


class Dimensions(unittest.TestCase):
    def test_box_sum_matches_counting_every_neighbour(self):
        A = (np.random.default_rng(2).random((5, 5, 5)) < .4).astype(np.uint8)
        brute = np.zeros(A.shape, int)
        for i in (-1, 0, 1):
            for j in (-1, 0, 1):
                for k in (-1, 0, 1):
                    if (i, j, k) != (0, 0, 0):
                        brute += np.roll(A, (i, j, k), (0, 1, 2))
        self.assertTrue(np.array_equal(box_sum(A), brute))

    def test_zero_dimensions_is_one_cell_with_no_neighbours(self):
        self.assertEqual(int(box_sum(np.array(1, np.uint8))), 0)

    def test_conway_blinker(self):
        A = np.zeros((7, 7), np.uint8); A[3, 2:5] = 1
        B = step(step(A, (3, 3), (2, 3)), (3, 3), (2, 3))
        self.assertTrue(np.array_equal(A, B))

    def test_lift_runs_the_lower_world_exactly(self):
        A = seed(2, 16, np.random.default_rng(4), .4)
        b, s = lifted((3, 3), (2, 3), 2, 4)
        self.assertEqual((b, s), ((27, 27), (26, 35)))
        W = stack_copies(stack_copies(A, 0), 0)
        for _ in range(12):
            A = step(A, (3, 3), (2, 3)); W = step(W, b, s)
            self.assertTrue(all(np.array_equal(W[i, j], A) for i in range(3) for j in range(3)))

    def test_down_undoes_up_exactly(self):
        r = CONWAY
        for _ in range(6):
            r = up(r)
        for _ in range(6):
            r = down(r)
        self.assertEqual(r, CONWAY)
        self.assertEqual(rule_at(-3)[0][0], Fr(1, 81))

    def test_whole_number_check_going_down(self):
        with self.assertRaises(ValueError):
            lifted((3, 3), (2, 3), 2, 1)
        self.assertEqual(live_point_count(3), 26)

    def test_sound_is_deterministic_and_has_a_voice_per_axis(self):
        A = seed(3, 8, np.random.default_rng(1), .4)
        boards, _ = run(A, (5, 5), (4, 5), 12)
        self.assertEqual(len(births_by_axis(boards[0], boards[1])), 3)
        key = lambda sc: [(t.name, n.start, n.pitch) for t in sc.tracks for n in t.notes]
        self.assertEqual(key(score_from_run(boards)), key(score_from_run(boards)))
        self.assertGreater(render(score_from_run(boards)).shape[1], 0)


if __name__ == "__main__":
    unittest.main()
