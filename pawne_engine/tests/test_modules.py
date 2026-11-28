# HIGH-LEVEL, OUT-OF-SYSTEM WORK
import unittest, tempfile, json, os
from pathlib import Path
from pawne_engine import modules
from pawne_engine.modules import register, get, names, read_structure, load_plugin

S = {"nodes": [{"id": 0, "box": [0, 0, 10, 10]}, {"id": 1, "box": [20, 0, 60, 40]}, {"id": 2, "box": [0, 20, 9, 28]}], "edges": [{"from": 0, "to": 1}]}


class TestModules(unittest.TestCase):
    def test_builtins_and_listing(self):
        self.assertIn("doodle", names("reader")); self.assertIn("json", names("reader")); self.assertIn("heavy-beats", names("style")); self.assertIn("doodle", names("director"))
        with self.assertRaises(KeyError): get("reader", "no-such")
        with self.assertRaises(ValueError): register("nonsense", "x", 1)

    def test_swap_reader_and_annotators_in_order(self):
        register("reader", "fixed", lambda path: json.loads(json.dumps(S)))
        def tag_a(pic, s): s = dict(s); s["nodes"] = [dict(n, a=1) for n in s["nodes"]]; return s
        def tag_b(pic, s): s = dict(s); s["nodes"] = [dict(n, b=n.get("a", 0) + 1) for n in s["nodes"]]; return s
        register("annotator", "tag_a", tag_a); register("annotator", "tag_b", tag_b)
        with tempfile.TemporaryDirectory() as t:
            pic = Path(t) / "x.png"; pic.write_bytes(b"not read by this reader")
            out = read_structure(str(pic), "fixed", ["tag_a", "tag_b"])
            self.assertEqual([n["b"] for n in out["nodes"]], [2, 2, 2])                       # b saw a: they ran in the named order
            self.assertEqual(len(out["edges"]), 1)
        self.assertEqual(read_structure(S, "fixed")["nodes"], S["nodes"])                      # a ready structure passes straight through

    def test_annotator_may_not_drop_nodes(self):
        register("annotator", "dropper", lambda pic, s: {"nodes": s["nodes"][:1], "edges": []})
        with self.assertRaises(ValueError): read_structure(S, "doodle", ["dropper"])

    def test_annotator_may_not_replace_nodes_or_drop_edges(self):
        register("annotator", "replacer", lambda pic, s: {
            "nodes": [{"id": 10 + i, "box": n["box"]} for i, n in enumerate(s["nodes"])],
            "edges": list(s["edges"]),
        })
        register("annotator", "edge_dropper", lambda pic, s: {
            "nodes": [dict(n, label="kept") for n in s["nodes"]],
            "edges": [],
        })
        with self.assertRaises(ValueError):
            read_structure(S, "doodle", ["replacer"])
        with self.assertRaises(ValueError):
            read_structure(S, "doodle", ["edge_dropper"])

    def test_plugin_file_adds_pieces_without_touching_the_engine(self):
        root = Path(__file__).resolve().parents[1] / "examples" / "plugin_example.py"
        load_plugin(root)
        self.assertIn("sizes", names("annotator")); self.assertIn("half-time-ghost", names("style"))
        out = read_structure(S, "doodle", ["sizes"])
        self.assertEqual([n["size_label"] for n in out["nodes"]], ["middling", "large", "middling"])
        from pawne_engine.remix import apply_style
        import numpy as np
        pcm = np.random.default_rng(1).standard_normal((2, 48000 * 4)) * 0.1
        y = apply_style(pcm, [(0, 96000), (96000, 192000)], "half-time-ghost", 1, 0.5)
        self.assertEqual(y.shape, pcm.shape); self.assertTrue(np.isfinite(y).all())
        with self.assertRaises(FileNotFoundError): load_plugin("/no/such/file.py")
