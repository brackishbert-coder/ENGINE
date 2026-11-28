# HIGH-LEVEL, OUT-OF-SYSTEM WORK
import unittest
import numpy as np
from PIL import Image
from pawne_engine.theme import read_theme, apply_theme
from pawne_engine.story import make_script
from pawne_engine.cast import load_cast


def stripes(vertical=False, colour=(200, 30, 30), bg=(240, 240, 230), n=16, size=128):
    a = np.zeros((size, size, 3), np.uint8); a[:] = bg
    for i in range(0, size, size // n * 2):
        if vertical: a[:, i:i + size // n] = colour
        else: a[i:i + size // n, :] = colour
    return Image.fromarray(a)


class Theme(unittest.TestCase):
    def test_dark_and_light_pictures(self):
        light = read_theme(stripes(bg=(250, 250, 250), colour=(200, 200, 200)))["dials"]["brightness"]
        dark = read_theme(stripes(bg=(10, 10, 10), colour=(60, 60, 60)))["dials"]["brightness"]
        self.assertGreater(light, dark + 0.5)

    def test_warm_and_cool(self):
        warm = read_theme(stripes(colour=(230, 60, 20)))["dials"]["warmth"]
        cool = read_theme(stripes(colour=(20, 60, 230)))["dials"]["warmth"]
        self.assertGreater(warm, 0.3); self.assertLess(cool, -0.3)

    def test_busy_picture_has_more_busyness(self):
        self.assertGreater(read_theme(stripes(n=32))["dials"]["busyness"], read_theme(stripes(n=2))["dials"]["busyness"])

    def test_lean_follows_the_strokes_and_straight_means_calm(self):
        h = read_theme(stripes(vertical=False))["dials"]; v = read_theme(stripes(vertical=True))["dials"]
        self.assertAlmostEqual(h["lean_degrees"], 0, delta=8) if h["lean_degrees"] < 90 else self.assertAlmostEqual(h["lean_degrees"], 180, delta=8)
        self.assertAlmostEqual(v["lean_degrees"], 90, delta=8)
        self.assertLess(h["turbulence"], 0.3)
        noise = Image.fromarray((np.random.default_rng(1).random((128, 128, 3)) * 255).astype(np.uint8))
        self.assertGreater(read_theme(noise)["dials"]["turbulence"], 0.7)

    def test_symmetry(self):
        a = np.zeros((128, 128, 3), np.uint8); a[:, :40] = 255
        sym = np.zeros((128, 128, 3), np.uint8); sym[:, :30] = 255; sym[:, 98:] = 255
        self.assertGreater(read_theme(Image.fromarray(sym))["dials"]["symmetry"], read_theme(Image.fromarray(a))["dials"]["symmetry"])

    def test_dials_stay_separate_in_the_output(self):
        r = read_theme(stripes())
        self.assertEqual(set(r["dials"]), {"brightness", "warmth", "busyness", "turbulence", "lean_degrees", "symmetry"})

    def test_looks_move_from_one_picture_to_the_next(self):
        light, dark = read_theme(stripes(bg=(250, 250, 250), colour=(200, 200, 200))), read_theme(stripes(bg=(10, 10, 10), colour=(60, 60, 60)))
        sc = apply_theme(make_script([], load_cast("/x"), 180.0), [light, dark])
        b = [s["look"]["brightness"] for s in sc["scenes"]]
        self.assertGreater(b[0], b[-1] + 0.3); self.assertTrue(all(x >= y - 1e-9 for x, y in zip(b, b[1:])))
        self.assertTrue(all(abs(sum(s["look"]["weights"]) - 1) < 0.02 for s in sc["scenes"]))

    def test_busier_theme_cuts_faster_and_one_picture_works(self):
        busy, calm = read_theme(stripes(n=32)), read_theme(stripes(n=2))
        s = make_script([], load_cast("/x"), 120.0)
        self.assertLess(apply_theme(s, [busy])["scenes"][0]["look"]["cut_seconds"], apply_theme(s, [calm])["scenes"][0]["look"]["cut_seconds"])
        with self.assertRaises(ValueError): apply_theme(s, [])

    def test_original_script_is_not_changed(self):
        s = make_script([], load_cast("/x"), 120.0); apply_theme(s, [read_theme(stripes())])
        self.assertNotIn("look", s["scenes"][0])


if __name__ == "__main__":
    unittest.main()
