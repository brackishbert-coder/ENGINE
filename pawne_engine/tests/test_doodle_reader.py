# HIGH-LEVEL, OUT-OF-SYSTEM WORK
import json
import tempfile
import unittest
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

from pawne_engine.doodle_reader import read_doodle, interpret_to_structure
from pawne_engine.doodle_reader.pixels import label, maxfilter, boxblur
from pawne_engine.ingest.inputs import Request, inventory
from pawne_engine.ingest.structure import build_structure


def make_sheet(path):
    """A box with a round place inside it, and a row of small letters under the box."""
    im = Image.new("RGB", (480, 360), (240, 238, 232))
    d = ImageDraw.Draw(im)
    d.rectangle((60, 40, 420, 250), outline=(20, 20, 160), width=5)
    d.ellipse((190, 90, 290, 190), outline=(20, 20, 160), width=5)
    for k in range(6):                                           # six small L shapes in a row: writing
        x = 120 + k * 36
        d.line((x, 290, x, 310), fill=(10, 10, 10), width=3)
        d.line((x, 310, x + 12, 310), fill=(10, 10, 10), width=3)
    im.save(path)


class DoodleReader(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.pic = str(Path(self.dir) / "sheet.png")
        make_sheet(self.pic)

    def test_labelling_matches_hand_count(self):
        m = np.zeros((8, 10), bool)
        m[1:3, 1:4] = True; m[5:7, 5:9] = True; m[3, 4] = True           # the last touches the first only at a corner
        self.assertEqual(label(m, 4)[1], 3)
        self.assertEqual(label(m, 8)[1], 2)

    def test_filters(self):
        a = np.zeros((9, 9)); a[4, 4] = 1.0
        self.assertEqual(float(maxfilter(a, 2)[2:7, 2:7].min()), 1.0)
        self.assertAlmostEqual(float(boxblur(np.ones((9, 9)), 2).min()), 1.0)

    def test_finds_places_containment_and_writing(self):
        res = read_doodle(self.pic, find_sheet=False)
        st = interpret_to_structure(res, "test sheet")
        kinds = [n["kind"] for n in st["nodes"]]
        self.assertEqual(kinds.count("place"), 2)                     # the box's inside and the round place
        self.assertEqual(kinds.count("writing"), 1)                   # the row of letters
        inside = [e for e in st["edges"] if e["why"] == "inside"]
        self.assertEqual(len(inside), 1)                              # the round place sits inside the box
        round_place = next(n for n in st["nodes"] if n["kind"] == "place" and "round" in n["note"])
        self.assertEqual(inside[0]["to"], round_place["id"])
        self.assertEqual(round_place["colour"], "blue")
        self.assertEqual(st["readouts"]["writing_groups"], 1)

    def test_same_picture_gives_the_same_structure(self):
        a = interpret_to_structure(read_doodle(self.pic, find_sheet=False))
        b = interpret_to_structure(read_doodle(self.pic, find_sheet=False))
        self.assertEqual(json.dumps(a, sort_keys=True), json.dumps(b, sort_keys=True))

    def test_blank_paper_gives_nothing(self):
        p = str(Path(self.dir) / "blank.png")
        Image.new("RGB", (300, 200), (235, 235, 230)).save(p)
        st = interpret_to_structure(read_doodle(p, find_sheet=False))
        self.assertEqual(st["nodes"], [])

    def test_the_film_maker_takes_the_output(self):
        st = interpret_to_structure(read_doodle(self.pic, find_sheet=False), "test sheet")
        f = str(Path(self.dir) / "page.json")
        Path(f).write_text(json.dumps(st))
        s = build_structure(inventory(Request(output=str(Path(self.dir) / "x.mp4"), structures=(f,))))
        self.assertEqual(len(s["nodes"]), len(st["nodes"]))
        self.assertEqual(len(s["edges"]), len(st["edges"]))
        self.assertEqual(s["issues"], [])


if __name__ == "__main__":
    unittest.main()
