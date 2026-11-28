# HIGH-LEVEL, OUT-OF-SYSTEM WORK
import unittest
import numpy as np
from pawne_engine.characters.dynamics import Page, PLANES, PLANES_AT


def tiny_art():
    parts = [{"id": i, "char": i, "colour": (200, 40 * i, 90), "area": 100 + i, "ink": False} for i in range(3)]
    chars = [{"id": i, "main": (200, 40 * i, 90), "centroid": (50.0 + 30 * i, 60.0), "area": 100 + i, "parts": [i]} for i in range(3)]
    return {"size": (200, 120), "parts": parts, "characters": chars, "relations": [{"a": 0, "b": 1, "kind": "touch", "weight": 3.0}]}


class TestGrow(unittest.TestCase):
    def test_planes_for_any_dimension(self):
        self.assertEqual(len(PLANES_AT[7]), 21); self.assertEqual(PLANES[20], (5, 6)); self.assertEqual(PLANES_AT[5], tuple(range(10)))

    def test_world_grows_and_stays_exact(self):
        pg = Page(tiny_art(), ({}, {}), 3, 5)
        for _ in range(5):
            pg.step(0.05)
        self.assertTrue(pg.grow(23, "test")); self.assertFalse(pg.grow(10, "never shrinks"))
        for _ in range(5):
            pg.step(0.05)
        self.assertEqual(pg.pos.shape, (3, 23)); self.assertEqual(pg.R.shape, (23, 23))
        self.assertLess(pg.orthogonality_error(), 1e-12); self.assertEqual(pg.growth[-1]["to"], 23)
        self.assertEqual(pg.vertices5(0, np.zeros((2, 2))).shape, (2, 23))

    def test_set_home_grows_to_hold_every_coordinate(self):
        pg = Page(tiny_art(), ({}, {}), 3, 5); pg.set_home(1, np.arange(17.0))
        self.assertEqual(pg.N, 17); self.assertEqual(float(pg.home[1, 16]), 16.0)
