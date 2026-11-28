# HIGH-LEVEL, OUT-OF-SYSTEM WORK
import unittest, tempfile, json, io, contextlib
import numpy as np
from pathlib import Path
from pawne_engine.mapping import hear
from pawne_engine.mapping.build import world_from_json, world_from_structure
from pawne_engine.__main__ import main

PAGE = {"nodes": [{"id": f"n{i}", "box": [40 * i, 30 * (i % 3), 40 * i + 20, 30 * (i % 3) + 20]} for i in range(5)],
        "edges": [{"from": "n0", "to": "n1"}, {"from": "n1", "to": "n2"}, {"from": "n1", "to": "n3"}]}   # n4 has no link
DESC = {"places": {"a": [0, 0], "b": [20, 0]}, "sources": [{"name": "s", "at": "b", "gain": 8, "sound": {"note": 60, "every": 0.5}}],
        "listener": {"route": ["a"], "speed": 1.0}}


def level(desc, secs=3.0):
    w, route, speed, loop = world_from_json(desc, ".", secs)
    audio, _ = hear(w, w.route_of(route, speed, loop), seconds=secs)
    return float(np.sqrt((audio ** 2).mean()))


class TestMapCommand(unittest.TestCase):
    def test_a_drawn_page_becomes_a_map_that_visits_every_place(self):
        w, route, speed, loop = world_from_structure(PAGE, 1, 20.0)
        self.assertEqual(len(w.places), 5); self.assertEqual(len(w.roads), 3); self.assertEqual(sorted(route), sorted(w.places))
        audio, readout = hear(w, w.route_of(route, speed, loop), seconds=20.0)
        self.assertEqual(audio.shape[0], 2); self.assertTrue(all(v["closest_m"] < 1.5 for v in readout.values()))
        self.assertEqual(route[0], "place n0"); self.assertLess(route.index("place n1"), route.index("place n4"))        # linked places come before the unlinked one

    def test_a_wall_makes_the_source_quieter(self):
        open_level = level(DESC)
        walled = dict(DESC, walls=[[10, -5, 10, 5, 0.9]])
        self.assertLess(level(walled), 0.6 * open_level)

    def test_command_writes_sound_from_a_map_file_and_from_a_page(self):
        with tempfile.TemporaryDirectory() as t:
            m, p = Path(t, "m.json"), Path(t, "p.json"); m.write_text(json.dumps(DESC)); p.write_text(json.dumps(PAGE))
            for args in (["map", str(m), "--seconds", "3", "--out", str(Path(t, "a.wav"))], ["map", "--structure", str(p), "--seconds", "3", "--out", str(Path(t, "b.wav"))]):
                with contextlib.redirect_stdout(io.StringIO()):
                    self.assertEqual(main(args), 0)
            self.assertGreater(Path(t, "a.wav").stat().st_size, 10000); self.assertGreater(Path(t, "b.wav").stat().st_size, 10000)

    def test_bad_input_is_refused(self):
        with self.assertRaises(ValueError): world_from_structure({"nodes": [{"id": "x"}], "edges": []})
        with self.assertRaises(ValueError): world_from_json({"places": {"a": [0, 0]}, "sources": [{"name": "s", "at": "a", "sound": {}}]})
