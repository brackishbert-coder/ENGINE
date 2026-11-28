# HIGH-LEVEL, OUT-OF-SYSTEM WORK
import unittest
from pawne_engine.story_input.fragments import cut_story, classify, ascii_text
from pawne_engine.story_input.patch import patch_text, EDITS
from pawne_engine.story_input.overlay import make_overlay


class TestStoryInput(unittest.TestCase):
    def test_cut_drops_block_marks_only(self):
        frs = cut_story("a {\n  b\n}\n\n/*\n  c\n*/\n( 🦒 🦒 )\n")
        self.assertEqual([f["text"] for f in frs], ["a {", "b", "c", "( 🦒 🦒 )"])
        self.assertEqual([f["id"] for f in frs], ["story:00", "story:01", "story:02", "story:03"])

    def test_classify_three_ways(self):
        lit = {"r1": "( z e r o - 0 )", "r2": "( a z e r e z a - 0 )", "r3": "( a z e R e z a - 0 )"}
        self.assertEqual(classify("Zero-0", lit)[0], "parses")
        c, cands = classify("Reza-0", lit); self.assertEqual(c, "ambiguous"); self.assertEqual({r for r, _ in cands}, {"r2", "r3"})
        self.assertEqual(classify("universe++", lit)[0], "outside")

    def test_ascii_text_has_no_emoji(self):
        self.assertTrue(all(ord(c) < 128 for c in ascii_text("🦒 > 🌎 Reza₀ ∞")))

    def test_patch_refuses_other_layouts(self):
        with self.assertRaises(ValueError):
            patch_text("nothing here")
        text = "\n".join(old for old, _ in EDITS)
        self.assertIn("_story.review", patch_text(text))

    def test_overlay_reports_only_the_record(self):
        gov = {"story": {"fragments": [{"id": "story:00", "text": "universe++", "reading": "outside", "candidates": []}],
                         "events": [{"time": 5.0, "worker": 1, "fragment": "story:00", "event": "left", "kind": "unassigned", "candidates": [], "known": []}]},
               "exchanges": [{"time": 5.0, "teller": 0, "listener": 1, "rule": "story:00", "delivered": True, "learned": True}]}
        lines = make_overlay(gov, {0: "#a", 1: "#b"})(6.0)
        txt = " | ".join(t for t, _ in lines)
        self.assertIn("#a > #b", txt); self.assertIn("outside the grammar", txt); self.assertIn("left it in the remainder", txt); self.assertIn("heard 1/1", txt)


if __name__ == "__main__":
    unittest.main()
