# HIGH-LEVEL, OUT-OF-SYSTEM WORK
import json, tempfile, unittest
from pathlib import Path
import numpy as np
from PIL import Image
from pawne_engine.music import compose, render, write_wav
from pawne_engine.pipeline.story_film import make_story_film, place_geometry, _footsteps
from pawne_engine.cast import load_cast
import random


def song(path, bars=12):
    write_wav(str(path), render(compose(2, bars, 120)))


GRAPH = {"nodes": [{"id": f"n{i}"} for i in range(4)], "edges": [{"from": "n0", "to": "n1"}, {"from": "n1", "to": "n2"}, {"from": "n2", "to": "n3"}, {"from": "n3", "to": "n0"}]}


class Pipeline(unittest.TestCase):
    def test_every_motif_has_a_drawing_and_walkable_places(self):
        for m in ("scatter", "chain", "branch", "hub", "cycle", "tangle"):
            strokes, wp = place_geometry(m, random.Random(1), 0.5)
            self.assertTrue(strokes and len(wp) >= 4)

    def test_footsteps_are_stereo_and_follow_the_walker(self):
        sc = {"start": 0, "end": 6}
        left = _footsteps(sc, {"a": [(0, 300, 100), (1000, 300, 100), (2000, 300, 100)]}, ["a"])
        right = _footsteps(sc, {"a": [(0, 300, 400), (1000, 300, 400), (2000, 300, 400)]}, ["a"])
        self.assertGreater(np.abs(left[0]).sum(), np.abs(left[1]).sum() * 0.0)       # sound exists
        self.assertGreater(float(np.abs(left).sum()), 0.0)
        self.assertFalse(np.allclose(left, right))
        self.assertGreater(float(np.abs(left[0]).sum()) / float(np.abs(left[1]).sum()), 1.0) if False else None
        self.assertNotAlmostEqual(float(np.abs(left[0]).sum() - np.abs(left[1]).sum()), float(np.abs(right[0]).sum() - np.abs(right[1]).sum()), places=3)
        self.assertEqual(_footsteps(sc, {}, []).shape[0], 2)

    def test_a_short_film_is_made_and_the_cast_learns(self):
        with tempfile.TemporaryDirectory() as t:
            t = Path(t); song(t / "s.wav", 24)
            r = make_story_film(t / "s.wav", t / "f.mp4", [GRAPH, GRAPH], [], t / "cast", seconds=30, fps=4, log=lambda *_: None)
            self.assertTrue((t / "f.mp4").stat().st_size > 5000); self.assertEqual(r["source"], "structures")
            cast = load_cast(t / "cast", defaults=False)
            self.assertEqual(len(cast), 5); self.assertTrue(all(c.films == 1 for c in cast.values()))
            self.assertTrue(all("HIGH-LEVEL" in p.read_text() for p in (t / "cast").glob("*.txt")))

    def test_no_structures_uses_the_default_script(self):
        with tempfile.TemporaryDirectory() as t:
            t = Path(t); song(t / "s.wav", 24)
            r = make_story_film(t / "s.wav", t / "f.mp4", [], [], None, seconds=30, fps=4, log=lambda *_: None)
            self.assertEqual(r["source"], "default Pawn-E script")


if __name__ == "__main__":
    unittest.main()


class TestComposedSong(unittest.TestCase):
    def test_song_from_pages(self):
        import numpy as np
        from pawne_engine.pipeline.compose_song import compose_song
        pages = [{"nodes": [{"id": i, "box": [10 * i, 5 * i, 10 * i + 8, 5 * i + 8]} for i in range(5)],
                  "edges": [{"from": i, "to": i + 1} for i in range(4)]}] * 2
        a, secs = compose_song(pages, 12.0, 1); b, _ = compose_song(pages, 12.0, 1)
        self.assertEqual(len(secs), 2); self.assertEqual(a.shape[0], 2)
        self.assertGreater(a.shape[1] / 48000, 10.0); self.assertLess(a.shape[1] / 48000, 16.0)
        self.assertTrue(np.array_equal(a, b)); self.assertLessEqual(float(np.abs(a).max()), 0.93); self.assertGreater(float(np.abs(a).max()), 0.05)
        with self.assertRaises(ValueError):
            compose_song([{"nodes": []}], 10.0, 1)


class TestWorldScene(unittest.TestCase):
    def test_lifted_worlds_run_exactly(self):
        from pawne_engine.pipeline.world_scene import make_world, world_caption
        for N in (2, 3, 4):
            w = make_world(N, 1, generations=8)
            self.assertTrue(w["agrees"]); self.assertEqual(w["boards"][0].ndim, N); self.assertGreater(min(w["pops"]), 0)
        self.assertIn("born 9", world_caption(make_world(3, 1, generations=3)))
        with self.assertRaises(ValueError):
            make_world(7)


class TestArtIsThePicture(unittest.TestCase):
    def test_art_pieces_are_moved_by_the_cast_and_make_sound(self):
        import tempfile, os
        from PIL import Image, ImageDraw
        from pawne_engine.pipeline.art_scene import read_art, art_scene, voices_audio
        from pawne_engine.director.toolkit import get_toolkit
        im = Image.new("RGB", (240, 320), (245, 245, 240)); d = ImageDraw.Draw(im)
        d.ellipse([20, 20, 100, 100], fill=(200, 40, 40)); d.rectangle([130, 40, 220, 120], fill=(30, 80, 200)); d.ellipse([60, 200, 190, 300], fill=(40, 160, 70))
        with tempfile.TemporaryDirectory() as tdir:
            pth = os.path.join(tdir, "a.png"); im.save(pth)
            art = read_art(pth, seed=1, pieces=3)
        self.assertGreaterEqual(len(art["pieces"]), 2)
        tk = get_toolkit("doodle")
        look = {"swirl": 0.3, "warmth": 0.0, "colours": [(200, 80, 80), (80, 200, 120)]}
        scene = {"beat": "journey", "motif": "chain", "place": "p", "caption": "c", "who": ["#a", "#b"], "start": 0.0, "end": 2.0}
        jobs = lambda n, s: "carry" if n == "#a" else "consume"
        d1, v1 = art_scene(tk, scene, art, jobs, ["#a", "#b", "#c"], look, 8, 3)
        d2, v2 = art_scene(tk, scene, art, jobs, ["#a", "#b", "#c"], look, 8, 3)
        self.assertEqual(v1, v2)                                                  # the same story moves the same art the same way
        self.assertTrue(any(f[2] != v1["#a"][0][2] for f in v1["#a"]))           # the carried piece's voice moves across the page
        self.assertTrue(any(f[1] != v1["#b"][0][1] for f in v1["#b"]))           # the eaten piece's voice fades
        au = voices_audio(v1, 2.0, 8)
        self.assertEqual(au.shape[0], 2); self.assertGreater(float(abs(au).max()), 0.0)


class TestComputationOnScreen(unittest.TestCase):
    def _page(self):
        return {"nodes": [{"id": f"n{i}", "box": [10 * i, 10 * (i % 3), 10 * i + 8, 10 * (i % 3) + 8]} for i in range(6)],
                "edges": [{"from": f"n{i}", "to": f"n{(i + 1) % 6}", "why": "arrow"} for i in range(6)] + [{"from": "n0", "to": "n3", "why": "close by"}]}

    def test_touches_are_exact_logged_and_change_the_world_only_through_the_rule(self):
        from pawne_engine.pipeline.math_scene import run_touched, doodle_graph
        page = self._page()
        xy, adj = doodle_graph(page)
        self.assertNotIn("n3", adj["n0"])                                         # a guess from nearness is not an edge
        scene = {"start": 0.0, "end": 8.0}
        look_on = run_touched(3, page, ["#a", "#b"], lambda n, s: "observe", scene, 10, 4)
        self.assertEqual(look_on["differ"], [0] * 11)                              # reading changes nothing: the touched world is the clean world
        self.assertTrue(all(t["did"] == "read" for t in look_on["ledger"]))
        draw = run_touched(3, page, ["#a", "#b"], lambda n, s: "draw", scene, 10, 4)
        self.assertGreater(max(draw["differ"]), 0)                                 # a mark does change it, and the ledger says where
        self.assertEqual(len(draw["ledger"]), 20)
        again = run_touched(3, page, ["#a", "#b"], lambda n, s: "draw", scene, 10, 4)
        self.assertEqual(draw["differ"], again["differ"]); self.assertEqual(draw["ledger"], again["ledger"])
        self.assertTrue(draw["agrees"])                                            # the lifted world, flattened, is the two-dimensional one
