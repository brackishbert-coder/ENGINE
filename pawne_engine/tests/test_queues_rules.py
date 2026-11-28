# HIGH-LEVEL, OUT-OF-SYSTEM WORK
import unittest
from pawne_engine.queues.rules import rule_from_relation
from pawne_engine.queues.grammar import Grammar, fits_levels


class TestRules(unittest.TestCase):
    def test_travelled_relation_lets_a_pairing_fit(self):
        pairs = [{"object": "c0", "text": "Reza∞", "art": "p:char1", "place": "Port"}, {"object": "c1", "text": "🦒", "art": "p:char2", "place": "Port"}]
        r = rule_from_relation({"kind": "touch", "a": "p:char1", "b": "p:char2"}, pairs)
        self.assertEqual(sorted(r["produces"]), ["Reza∞", "🦒"])
        g = Grammar(); per = g.copy(); per.add(r)
        self.assertIsNone(fits_levels("Reza∞", "p:char1", g, g, g)[0])
        self.assertEqual(fits_levels("Reza∞", "p:char1", g, g, per)[0], "personal")
        self.assertIsNone(fits_levels("Reza∞", "p:char9", g, g, per)[0])          # wrong art: the pairing does not fit
