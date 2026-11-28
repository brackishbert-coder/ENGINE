# HIGH-LEVEL, OUT-OF-SYSTEM WORK
import math, unittest
import numpy as np
from PIL import Image, ImageDraw

from pawne_engine.characters.extract import read_page
from pawne_engine.characters import dynamics as D


def _picture(path):
    im = Image.new("RGB", (240, 400), (236, 232, 222)); d = ImageDraw.Draw(im)
    d.rectangle([20, 20, 220, 380], fill=(250, 250, 248))
    d.ellipse([40, 40, 100, 100], fill=(210, 50, 60)); d.ellipse([140, 50, 200, 110], fill=(40, 90, 200))
    d.rectangle([60, 220, 180, 330], fill=(40, 170, 90)); d.rectangle([90, 250, 130, 290], fill=(250, 210, 40))
    im.save(path)


class TestRead(unittest.TestCase):
    def test_finds_separate_things_and_what_sits_inside(self):
        import tempfile, os
        f = tempfile.NamedTemporaryFile(suffix=".png", delete=False); f.close()
        try:
            _picture(f.name); a = read_page(f.name, seed=1, side=400)
        finally:
            os.unlink(f.name)
        words = sorted(c["colours"][0] for c in a["characters"])
        self.assertEqual(len(a["characters"]), 4, words)                             # the disc, the other disc, the square, the square in the square
        for w in ("red", "blue", "green"):
            self.assertIn(w, words)
        self.assertTrue(any(r["kind"] == "inside" for r in a["relations"]))        # the yellow square sits in the green one
        self.assertTrue(any(r["kind"] == "above" for r in a["relations"]))
        for p in a["parts"]:
            self.assertTrue(p["kind"] in ("fill", "line"))


class TestFigure(unittest.TestCase):
    def _art(self):
        import tempfile, os
        f = tempfile.NamedTemporaryFile(suffix=".png", delete=False); f.close()
        try:
            _picture(f.name); return read_page(f.name, seed=1, side=400)
        finally:
            os.unlink(f.name)

    def test_a_shape_is_drawn_from_numbers_not_from_the_outline(self):
        from pawne_engine.characters.figure import figure_part
        a = self._art()
        for p in a["parts"]:
            k, pts, name = figure_part(p, 1)
            self.assertEqual(k, p["kind"]); self.assertGreater(len(pts), 5)
            lo = np.array(p["bbox"][:2]) - 0.5 * p["shape"]["major"]; hi = np.array(p["bbox"][2:]) + 0.5 * p["shape"]["major"]
            self.assertTrue(((pts >= lo - 1) & (pts <= hi + 1)).all())               # it sits where the part sat
            if p["kind"] == "fill":
                self.assertFalse(np.allclose(pts[: len(p["polygon"])].shape, 0))
        k1, p1, _ = figure_part(a["parts"][0], 5); k2, p2, _ = figure_part(a["parts"][0], 5)
        self.assertTrue(np.array_equal(p1, p2))                                       # the same numbers draw the same shape

    def test_a_disc_comes_back_as_something_round(self):
        from pawne_engine.characters.figure import figure_part
        a = self._art()
        disc = [p for p in a["parts"] if p["word"] == "red"][0]
        _, pts, _ = figure_part(disc, 1)
        w = np.ptp(pts[:, 0]); h = np.ptp(pts[:, 1])
        self.assertLess(abs(w - h) / max(w, h), 0.2)


class TestExact(unittest.TestCase):
    def test_rotation_is_orthogonal_with_determinant_one(self):
        rng = np.random.default_rng(3)
        for _ in range(20):
            R = D.rotation(rng.uniform(-3, 3, 6), range(6))
            self.assertLess(np.abs(R.T @ R - np.eye(4)).max(), 1e-12)
            self.assertAlmostEqual(float(np.linalg.det(R)), 1.0, places=10)

    def test_five_dimensional_turn_is_orthogonal(self):
        rng = np.random.default_rng(4)
        R = D.rotation(rng.uniform(-3, 3, 10), range(10), 5)
        self.assertEqual(R.shape, (5, 5)); self.assertLess(np.abs(R.T @ R - np.eye(5)).max(), 1e-12)
        self.assertAlmostEqual(float(np.linalg.det(R)), 1.0, places=10)

    def test_a_figure_bends_through_the_other_axes_not_just_turns(self):
        from pawne_engine.characters.extract import read_page
        import tempfile, os
        f = tempfile.NamedTemporaryFile(suffix=".png", delete=False); f.close()
        try:
            _picture(f.name); art = read_page(f.name, seed=1, side=400)
        finally:
            os.unlink(f.name)
        st = ({0: (0.1, 0.1), 1: (0.9, 0.9)}, {0: [1], 1: []})
        pg = D.Page(art, st, 1, 5)
        for _ in range(30):
            pg.step(0.1)
        pts = np.array([[-0.3, -0.3], [0.3, -0.3], [0.3, 0.3], [-0.3, 0.3]])
        X, Y, Z, F = pg.project(0, pts)
        self.assertGreater(float(np.ptp(F)), 1e-4)                                   # the corners are at different depths, so at different sizes
        pg.fold[:] = 0.0
        X0, Y0, Z0, F0 = pg.project(0, pts)
        self.assertGreater(float(np.abs(X - X0).max() + np.abs(Y - Y0).max()), 1e-4)  # and with the fold it is not the same picture as the rigid one

    def test_loops_and_pieces_are_whole_numbers_that_add_up(self):
        tri = D.invariants(4, [(0, 1), (1, 2), (2, 0)])                           # a triangle and a lone node
        self.assertEqual((tri["b0"], tri["b1"], tri["euler"]), (2, 1, 1))
        joined = D.invariants(4, [(0, 1), (1, 2), (2, 0), (2, 3)])
        self.assertEqual((joined["b0"], joined["b1"]), (1, 1))
        self.assertEqual(D.invariants(3, [(0, 1), (1, 0), (2, 2)])["edges"], 1)   # duplicates and self-loops do not count

    def test_coupled_clocks_agree_and_free_ones_do_not(self):
        n = 6; W = np.ones((n, n)) - np.eye(n); th = np.linspace(0, 5, n); om = np.full(n, 1.0)
        a = th.copy(); b = th.copy()
        for _ in range(400):
            a = D.kuramoto_step(a, om, W, 2.0, 0.02); b = D.kuramoto_step(b, om, W, 0.0, 0.02)
        self.assertGreater(D.order_parameter(a)[0], 0.99)
        self.assertLess(D.order_parameter(b)[0], 0.9)

    def test_page_nodes_are_laid_in_reading_order(self):
        chars = [{"centroid": (50, 300)}, {"centroid": (50, 20)}, {"centroid": (50, 160)}]
        got = D.lay_page_on_art({"a": (0.5, 0.9), "b": (0.5, 0.1), "c": (0.5, 0.5)}, chars)
        self.assertEqual((got["b"], got["c"], got["a"]), (1, 2, 0))


class TestScene(unittest.TestCase):
    def test_a_scene_builds_and_stays_orthogonal(self):
        import tempfile, os
        from pawne_engine.director.toolkit import get_toolkit
        from pawne_engine.pipeline.cutout_scene import cutout_scene
        f = tempfile.NamedTemporaryFile(suffix=".png", delete=False); f.close()
        try:
            _picture(f.name); art = read_page(f.name, seed=1, side=400)
        finally:
            os.unlink(f.name)
        st = {"nodes": [{"id": i, "box": [i * 10, i * 10, i * 10 + 8, i * 10 + 8]} for i in range(4)], "edges": [{"from": 0, "to": 1}, {"from": 1, "to": 2}, {"from": 2, "to": 3}]}
        sc = {"beat": "party", "start": 0.0, "end": 2.0, "who": [], "motif": "x", "place": "", "caption": ""}
        d, voices, run = cutout_scene(get_toolkit("doodle"), sc, art, st, {}, 8, 1)
        self.assertEqual(run["N"], 5); self.assertLess(run["max_orthogonality_error"], 1e-12)
        self.assertEqual(len(next(iter(voices.values()))), len(d.specs))
        self.assertGreaterEqual(run["topology_after"]["edges"], run["topology_before"]["edges"])


if __name__ == "__main__":
    unittest.main()


class TestGovernment(unittest.TestCase):
    def _gov(self):
        rng = np.random.default_rng(2); cl = rng.normal(size=(15, 20)).tolist()
        ex = [{"time": 1.0, "teller": 0, "listener": 1, "rule": "ending-2", "dimension": 17, "packet": rng.normal(size=17).tolist(), "decoded": "ending-2", "delivered": True, "learned": True, "_cloud": np.array(cl), "_candidate": 3},
              {"time": 3.0, "teller": 1, "listener": 0, "rule": "gap", "dimension": 17, "packet": rng.normal(size=17).tolist(), "decoded": "gap", "delivered": True, "learned": False, "_cloud": np.array(cl), "_candidate": 5}]
        me = [{"time": 2.0, "characters": [0, 1], "character_tags": ["#a", "#b"], "place": "Somewhere", "midpoint": [1200.0, 1500.0], "offer_id": "x", "decision": "unresolved"}]
        ag = {"coordinates": rng.normal(size=(5, 17)).tolist()}
        return {"meetings": me, "exchanges": ex, "agency": ag}

    def test_recorded_exchanges_play_and_only_learned_ones_open_links(self):
        from pawne_engine.pipeline.government import GovernmentHook
        from pawne_engine.pipeline.cutout_scene import cutout_scene
        from pawne_engine.director.toolkit import get_toolkit
        from pawne_engine.characters.extract import read_page
        import tempfile, os
        f = tempfile.NamedTemporaryFile(suffix=".png", delete=False); f.close()
        try:
            _picture(f.name); art = read_page(f.name, seed=1, side=400)
        finally:
            os.unlink(f.name)
        st = {"nodes": [{"id": i, "box": [i * 10, i * 10, i * 10 + 8, i * 10 + 8]} for i in range(4)], "edges": [{"from": 0, "to": 1}, {"from": 1, "to": 2}]}
        h = GovernmentHook(self._gov(), {}, 0.0, 5.0, 1)
        d, v, run = cutout_scene(get_toolkit("doodle"), {"beat": "party", "start": 0.0, "end": 5.0}, art, st, {}, 4, 1, 5, False, True, True, h)
        ex = run["hook"]["exchanges"]
        self.assertEqual(len(ex), 2)
        self.assertTrue(ex[0]["link_opened"]); self.assertFalse(ex[1]["link_opened"])
        self.assertEqual(run["hook"]["learned_pairs"], [[0, 1]])
        self.assertEqual(run["hook"]["open_offers"], ["x"])
        self.assertLess(run["max_orthogonality_error"], 1e-12)

