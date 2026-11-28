# HIGH-LEVEL, OUT-OF-SYSTEM WORK
import unittest
from pawne_engine.queues.closures import extract


class TestClosures(unittest.TestCase):
    def test_four_from_one_bracket(self):
        r = extract("( 😴 🛌 💭 )")
        self.assertEqual([o["text"] for o in r["objects"]], ["( 😴 🛌 💭 )", "😴", "🛌", "💭"])
        self.assertEqual([o["parent"] for o in r["objects"]], [None, "c000", "c000", "c000"])

    def test_dotted_is_one_unit_and_nests(self):
        r = extract("[ WES.a.SEW ]"); t = {o["text"]: o for o in r["objects"]}
        self.assertEqual(t["WES.a.SEW"]["parent"], t["[ WES.a.SEW ]"]["id"])

    def test_brackets_cross_lines(self):
        r = extract("if x {\n  a ( 🦒 )\n}")
        self.assertIn("{\n  a ( 🦒 )\n}", [o["text"] for o in r["objects"]])

    def test_emoji_with_selector_is_one(self):
        self.assertEqual([o["text"] for o in extract("📡👁️")["objects"]], ["📡", "👁️", "📡👁️"])

    def test_quotes_and_unmatched(self):
        r = extract('say "hi" ) (')
        self.assertIn('"hi"', [o["text"] for o in r["objects"]]); self.assertEqual(len(r["unmatched_brackets"]), 2)


class TestSpacing(unittest.TestCase):
    def test_hyphen_joins_without_spaces(self):
        texts = [o["text"] for o in extract("Reza-0 -> Zero-0 ; a - b")["objects"]]
        self.assertIn("Reza-0", texts); self.assertIn("Zero-0", texts); self.assertIn("-", texts); self.assertIn("->", texts)
        self.assertNotIn("Reza", texts)


class TestSpacesDecide(unittest.TestCase):
    def test_space_makes_a_new_endpoint(self):
        t = [o["text"] for o in extract("Reza∞ Reza ∞ universe++")["objects"]]
        self.assertEqual(t, ["Reza∞", "Reza", "∞", "universe++"])


class TestAttached(unittest.TestCase):
    def test_word_touching_bracket(self):
        t = [o["text"] for o in extract("bit(1) => x")["objects"]]
        for want in ("bit(1)", "(1)", "1", "bit"):
            self.assertIn(want, t)


class TestJoined(unittest.TestCase):
    def test_emoji_touching_emoji(self):
        t = [o["text"] for o in extract("( 😴💭🦒 ) 📡👁️")["objects"]]
        for want in ("( 😴💭🦒 )", "😴💭🦒", "😴", "💭", "🦒", "📡👁️", "📡", "👁️"):
            self.assertIn(want, t)
