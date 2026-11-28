# HIGH-LEVEL, OUT-OF-SYSTEM WORK
import json, tempfile, unittest
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

from pawne_engine.director.chain import ChainDirector
from pawne_engine.director.toolkit import get_toolkit
from pawne_engine.ingest.film import layout, mix_speech, graph_scene, art_scene, _glow
from pawne_engine.ingest.inputs import Request, inventory
from pawne_engine.ingest.structure import build_structure
from pawne_engine.ingest.trace import trace_picture
from pawne_engine.mp4.director_bridge import director_frame_stream


def drawing(path):
    im = Image.new("RGB", (200, 160), (235, 230, 220))
    d = ImageDraw.Draw(im)
    d.line([(20, 30), (120, 30), (150, 90)], fill=(30, 30, 30), width=3)
    d.rectangle([40, 80, 100, 140], fill=(200, 140, 20))
    im.save(path)


class Chunk6(unittest.TestCase):
    def test_trace_finds_lines_and_fill(self):
        with tempfile.TemporaryDirectory() as t:
            p = Path(t) / "d.png"; drawing(p)
            r = trace_picture(p, seed=3)
            kinds = {s["kind"] for s in r["strokes"]}
            self.assertIn("fill", kinds); self.assertIn("line", kinds)
            self.assertEqual(r, trace_picture(p, seed=3))

    def test_layout_keeps_nodes_inside(self):
        ids = [f"n{i}" for i in range(9)]
        pos, r = layout(ids, [("n0", "n1"), ("n2", "n3")])
        self.assertEqual(set(pos), set(ids))
        for x, y in pos.values():
            self.assertTrue(40 <= x <= 680 and 70 <= y <= 440)

    def test_structure_notes_and_titles(self):
        with tempfile.TemporaryDirectory() as t:
            j = Path(t) / "g.json"
            j.write_text(json.dumps({"title": "T", "nodes": [{"id": "a", "say": "capital A", "note": "n"}, "b"],
                                     "edges": [{"from": "a", "to": "b"}]}))
            audio = Path(t) / "x.wav"
            import wave
            with wave.open(str(audio), "wb") as w:
                w.setnchannels(1); w.setsampwidth(2); w.setframerate(8000); w.writeframes(b"\0\0" * 8000)
            m = inventory(Request(output=str(Path(t) / "o.mp4"), audio=str(audio), structures=(str(j),)))
            s = build_structure(m)
            a = [n for n in s["nodes"] if n["label"] == "a"][0]
            self.assertEqual((a["say"], a["note"]), ("capital A", "n"))
            self.assertEqual(s["titles"]["structure:1"], "T")

    def test_scenes_chain_and_stream(self):
        tk = get_toolkit("doodle")
        nodes = [{"id": i, "label": i, "say": i, "note": ""} for i in "abc"]
        edges = [{"from": "a", "to": "b"}, {"from": "b", "to": "c"}, {"from": "c", "to": "a"}, {"from": "a", "to": "a"}]
        g, cues = graph_scene(tk, "G", nodes, edges, [1500, 2300, 3100], 4000, 12, 1, "narrator")
        art = {"size": (50, 50), "strokes": [{"points": [(5, 5), (40, 40)], "colour": (20, 20, 20), "width": 3, "kind": "line"}]}
        a, _ = art_scene(tk, "A", art, 1500, 12, 2)
        c = ChainDirector("x"); c.add(g); c.add(a)
        self.assertEqual(sum(ms for _, ms in c.specs), sum(ms for _, ms in g.specs) + sum(ms for _, ms in a.specs))
        n, it = director_frame_stream(c, 160, 96, 4)
        first = next(it)
        self.assertEqual(len(first), 160 * 96 * 3)
        self.assertTrue(cues)

    def test_glow_lifts_dark_ink(self):
        self.assertGreater(max(_glow((20, 20, 20))), 150)
        self.assertEqual(_glow((250, 10, 10)), (250, 10, 10))

    def test_mix_lowers_song_under_speech(self):
        song = np.ones((2, 48000 * 2)) * 0.5
        out = mix_speech(song, [(48000, np.zeros(2000))])
        self.assertLess(out[0, 48000 + 500], 0.3)
        self.assertAlmostEqual(out[0, 100], 0.5, places=3)


if __name__ == "__main__":
    unittest.main()
