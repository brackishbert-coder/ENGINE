# HIGH-LEVEL, OUT-OF-SYSTEM WORK
import tempfile, unittest
from pawne_engine.queues.grammar import read_bnf, Grammar, fit, fits_levels


class TestGrammar(unittest.TestCase):
    def setUp(self):
        f = tempfile.NamedTemporaryFile("w", suffix=".bnf", delete=False, encoding="utf-8")
        f.write('<doc> ::= <a> " + " <b>\n<a> ::= "( 🦒 😴 )"\n<b> ::= "[ x.y ]"\n'); f.close()
        self.g = Grammar(read_bnf(f.name))

    def test_exact_closures_produced(self):
        t, _ = self.g.produced()
        for want in ("( 🦒 😴 ) + [ x.y ]", "( 🦒 😴 )", "🦒", "[ x.y ]", "x.y", "+"):
            self.assertIn(want, t)
        self.assertNotIn("(🦒 😴)", t)                         # spacing matters: exact only

    def test_partial_counts_sub_closures(self):
        f = fit("( 🦒 💭 )", None, self.g)
        self.assertFalse(f["text"]); self.assertEqual(f["sub"], 1)

    def test_levels_in_order_and_new_rules(self):
        ext = self.g.copy(); per = self.g.copy(); per.add({"id": "r1", "kind": "relation", "produces": ["Reza∞"], "art": ["p:char1"]})
        self.assertEqual(fits_levels("🦒", None, self.g, ext, per)[0], "original")
        self.assertEqual(fits_levels("Reza∞", "p:char1", self.g, ext, per)[0], "personal")
        self.assertIsNone(fits_levels("nothing", None, self.g, ext, per)[0])
        self.assertTrue(fit("Reza∞", "p:char1", per)["art"])
