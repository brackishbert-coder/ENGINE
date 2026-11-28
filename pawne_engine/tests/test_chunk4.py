# HIGH-LEVEL, OUT-OF-SYSTEM WORK
import json
import os
import shutil
import subprocess
import tempfile
import types
import unittest
from pathlib import Path

from PIL import Image

from pawne_engine.director.export import export_gif
from pawne_engine.director.toolkit import ToolkitError, check_toolkit, get_toolkit, register_toolkit, toolkit_names
from pawne_engine.examples.town_film import make_film
from pawne_engine.mp4.director_bridge import captions_from_director, render_director_gif, render_director_mp4
from pawne_engine.mp4.mp4_writer import MP4Writer
from pawne_engine.wave import config
from pawne_engine.wave.render import run

PLAIN = "pawne_engine.director.samples.plain_toolkit"
SAMPLE_TOWN = Path(__file__).resolve().parents[1] / "director" / "samples" / "plain_town.py"


class Toolkits(unittest.TestCase):
    def test_default_and_sample_meet_the_contract(self):
        self.assertIn("doodle", toolkit_names())
        check_toolkit(get_toolkit("doodle"))
        check_toolkit(get_toolkit(PLAIN))

    def test_missing_pieces_are_named(self):
        with self.assertRaises(ToolkitError) as c:
            check_toolkit(types.SimpleNamespace(INK=(1, 1, 1)))
        self.assertIn("Stroke", str(c.exception))
        with self.assertRaises(ToolkitError):
            get_toolkit("no.such.toolkit")

    def test_register_by_name(self):
        register_toolkit("plain-test", get_toolkit(PLAIN))
        self.assertIs(get_toolkit("plain-test"), get_toolkit(PLAIN))


class WaveWithAnyToolkit(unittest.TestCase):
    def build(self, toolkit):
        with tempfile.TemporaryDirectory() as tmp:
            c = config.load(overrides={"dims": 4, "modes": [1, 2, 3, 5], "freqs_hz": [0.5, 0.7, 1.0, 1.4],
                                       "amps": [1, 0.8, 0.6, 0.5], "ratios": [1, 1.25, 1.5, 2], "seconds": 8.0,
                                       "capacities": [3], "credits_ms": 1000, "intro_draw_frames": 4,
                                       "out_dir": tmp, "basename": "t", "make_mp4": False})
            rep = run(c, log=lambda *_: None, toolkit=toolkit)
            self.assertTrue(all(rep["checks"].values()), rep["checks"])
            self.assertGreater(os.path.getsize(os.path.join(tmp, "t.gif")), 1000)
            return rep["fingerprint"]

    def test_default_toolkit(self):
        self.build(None)

    def test_plain_toolkit(self):
        self.build(PLAIN)

    def test_same_simulation_either_toolkit(self):
        self.assertEqual(self.build("doodle"), self.build(PLAIN))


class TownWithCustomDirector(unittest.TestCase):
    def test_sample_town_director_from_a_file(self):
        with tempfile.TemporaryDirectory() as t:
            out = Path(t) / "c.mp4"
            make_film(str(out), seconds=3, fps=12, size=(96, 64), director=str(SAMPLE_TOWN), log=lambda *a: None)
            self.assertGreater(out.stat().st_size, 1000)


class Gif(unittest.TestCase):
    def test_export_and_director_gif(self):
        frames = [(Image.new("RGB", (32, 24), (k * 10, 40, 90)), 80) for k in range(6)]
        with tempfile.TemporaryDirectory() as t:
            p = export_gif(frames, Path(t) / "a.gif")
            with Image.open(p) as im:
                self.assertEqual((im.n_frames, im.size), (6, (32, 24)))
        from doodle_director.doodle_director import Director, Stroke
        d = Director("g", seed=1)
        d.group("a", [Stroke("s", [(100, 200), (400, 200)], width=3)])
        d.draw("a", 6)
        with tempfile.TemporaryDirectory() as t:
            p = render_director_gif(d, Path(t) / "d.gif", fps=12, width=120, height=80)
            with Image.open(p) as im:
                self.assertGreater(im.n_frames, 2)


class Captions(unittest.TestCase):
    def director(self):
        from doodle_director.doodle_director import Director, Stroke
        d = Director("c", seed=2)
        d.group("a", [Stroke("s", [(100, 200), (500, 200)], width=3)])
        d.draw("a", 5, caption="First")
        d.hold(500, "Second")
        return d

    def test_cues_merge_and_cover_time(self):
        cues = captions_from_director(self.director())
        self.assertEqual([c[2] for c in cues], ["First", "Second"])
        self.assertEqual(cues[0][1], cues[1][0])

    def test_directors_without_captions_give_none(self):
        self.assertEqual(captions_from_director(types.SimpleNamespace(specs=[(1, 100), (2, 100)])), [])

    @unittest.skipUnless(shutil.which("ffprobe"), "independent reader unavailable")
    def test_subtitles_and_chapters_read_back(self):
        with tempfile.TemporaryDirectory() as t:
            out = Path(t) / "s.mp4"
            render_director_mp4(self.director(), out, fps=12, width=96, height=64, subtitles=True,
                                chapters=[(0, "Start"), (0.3, "Middle")])
            j = json.loads(subprocess.run(["ffprobe", "-v", "error", "-show_streams", "-show_chapters", "-of", "json",
                                           str(out)], capture_output=True, text=True).stdout)
            self.assertIn("subtitle", [s["codec_type"] for s in j["streams"]])
            self.assertEqual([c["tags"]["title"] for c in j["chapters"]], ["Start", "Middle"])
            srt = subprocess.run(["ffmpeg", "-v", "error", "-i", str(out), "-map", "0:s:0", "-f", "srt", "-"],
                                 capture_output=True, text=True).stdout
            self.assertIn("First", srt)
            self.assertIn("Second", srt)

    def test_writer_rejects_bad_chapters(self):
        with MP4Writer() as w:
            with self.assertRaises(ValueError):
                w.set_chapters([(-1, "x")])


if __name__ == "__main__":
    unittest.main()
