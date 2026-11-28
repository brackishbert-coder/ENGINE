# HIGH-LEVEL, OUT-OF-SYSTEM WORK
import unittest, tempfile
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw
from pawne_engine.doodle_reader import read_doodle, interpret_to_structure


def sheet(draw_fn, background=None, size=(420, 320), paper=(238, 140, 40)):
    im = Image.new("RGB", size, background or paper)
    d = ImageDraw.Draw(im)
    if background:
        d.polygon([(60, 30), (380, 50), (360, 300), (40, 280)], fill=paper)
    draw_fn(d)
    return im


class TestStrokeLinks(unittest.TestCase):
    def read(self, im, **opt):
        with tempfile.TemporaryDirectory() as t:
            p = Path(t, "x.png"); im.save(p)
            r = read_doodle(str(p), **opt)
            return r, interpret_to_structure(r, "t")

    def test_a_line_joins_two_shapes(self):
        def f(d):
            d.ellipse([60, 120, 120, 180], outline=(20, 20, 30), width=4); d.ellipse([300, 120, 360, 180], outline=(20, 20, 30), width=4)
            d.line([(120, 150), (300, 150)], fill=(20, 20, 30), width=4)
        r, s = self.read(sheet(f))
        self.assertGreaterEqual(r["report"]["line_links"], 1)
        self.assertTrue(any(e["why"] == "joined by a line" for e in s["edges"]))
        r2, s2 = self.read(sheet(f), stroke_links=False)
        self.assertEqual(r2["report"]["line_links"], 0)                                 # the old reading is still available

    def test_a_line_that_ends_in_nothing_joins_nothing(self):
        def f(d):
            d.ellipse([60, 120, 120, 180], outline=(20, 20, 30), width=4); d.line([(120, 150), (260, 150)], fill=(20, 20, 30), width=4)
        r, s = self.read(sheet(f))
        self.assertEqual(r["report"]["line_links"], 0)

    def test_background_around_a_tilted_sheet_is_not_read_as_ink(self):
        rng = np.random.default_rng(3)
        bg = (rng.random((320, 420)) * 255).astype(np.uint8)                              # grey noise, as busy as a quilted cover
        base = Image.fromarray(np.stack([bg] * 3, 2))
        d = ImageDraw.Draw(base); d.polygon([(210, 8), (412, 160), (210, 312), (8, 160)], fill=(238, 140, 40))      # a diamond: the corners of any crop are background
        d.ellipse([160, 100, 260, 200], outline=(20, 20, 30), width=4)
        r_masked, _ = self.read(base)
        r_plain, _ = self.read(base, mask_to_paper=False)
        self.assertLess(r_masked["report"]["ink_share"], 0.5 * r_plain["report"]["ink_share"])
        self.assertGreaterEqual(r_masked["report"]["places_kept"], 1)                     # the circle on the paper is still found

    def test_story_ignores_close_by_guesses(self):
        from pawne_engine.story.reader import page_motif
        guessed = {"nodes": [{"id": str(i)} for i in range(4)], "edges": [{"from": "0", "to": str(i), "why": "close by"} for i in (1, 2, 3)]}
        self.assertEqual(page_motif(guessed)["motif"], "scatter")
        drawn = {"nodes": guessed["nodes"], "edges": [dict(e, why="joined by a line") for e in guessed["edges"]]}
        self.assertEqual(page_motif(drawn)["motif"], "branch")
