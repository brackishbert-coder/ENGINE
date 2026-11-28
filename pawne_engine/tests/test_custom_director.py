# HIGH-LEVEL, OUT-OF-SYSTEM WORK
import tempfile
import unittest
from pathlib import Path

from PIL import Image

from pawne_engine.director.api import (DirectorError, check_director, get_town_director,
                                       register_town_director, town_director_names)
from pawne_engine.examples.town_film import make_film


class Plain:
    """The smallest possible director: flat colour that changes with the walkers' positions."""
    def __init__(self, town, sim, fps=12, credits=None):
        self.specs = [({"x": int(sim.pos[0, f, 0]) % 255}, 1000 // fps) for f in range(sim.pos.shape[1])]
        self.rendered = 0
    def render(self, spec, check=False):
        self.rendered += 1
        return Image.new("RGB", (64, 48), (spec["x"], 40, 90))


def plain_builder(town, sim, fps=12, credits=None, **kw):
    return Plain(town, sim, fps, credits)


class CustomDirector(unittest.TestCase):
    def test_default_registered(self):
        self.assertIn("doodle", town_director_names())

    def test_contract_checks(self):
        class Bad: specs = []
        with self.assertRaises(DirectorError): check_director(Bad())
        class Bad2: specs = [({}, -5)]; render = lambda s, x, check=False: None
        with self.assertRaises(DirectorError): check_director(Bad2())
        class Bad3: specs = [({}, 10)]
        with self.assertRaises(DirectorError): check_director(Bad3())

    def test_lookup_forms(self):
        self.assertIs(get_town_director(plain_builder), plain_builder)
        register_town_director("plain-test", plain_builder)
        self.assertIs(get_town_director("plain-test"), plain_builder)
        self.assertIs(get_town_director(f"{__name__}:plain_builder"), plain_builder)
        with self.assertRaises(DirectorError): get_town_director("no-such-director")
        with tempfile.TemporaryDirectory() as t:
            p = Path(t) / "mine.py"; p.write_text("def build_town_director(town, sim, **k):\n    return 1\n")
            self.assertTrue(callable(get_town_director(str(p))))
            q = Path(t) / "empty.py"; q.write_text("x = 1\n")
            with self.assertRaises(DirectorError): get_town_director(str(q))

    def test_film_with_custom_director(self):
        with tempfile.TemporaryDirectory() as t:
            out = Path(t) / "c.mp4"
            make_film(str(out), seconds=2, fps=12, size=(64, 48), director=plain_builder, log=lambda *a: None)
            self.assertGreater(out.stat().st_size, 1000)


if __name__ == "__main__":
    unittest.main()
