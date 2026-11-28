# HIGH-LEVEL, OUT-OF-SYSTEM WORK
import unittest
from pawne_engine.queues.closures import extract
from pawne_engine.queues.layout import layout


class TestLayout(unittest.TestCase):
    def setUp(self):
        self.objs = extract("( 😴 🛌 💭 ) bit(1) Reza∞")["objects"]
        self.units = [{"art": f"p:char{i}"} for i in range(3)]

    def test_same_seed_same_layout(self):
        a = layout(self.objs, self.units, ["A", "B"], 7); b = layout(self.objs, self.units, ["A", "B"], 7)
        self.assertEqual(a, b); self.assertEqual(len(a), len(self.objs))
        self.assertTrue(all(p["place"] in ("A", "B") for p in a))

    def test_seed_changes_layout(self):
        self.assertNotEqual(layout(self.objs, self.units, ["A", "B", "C"], 1), layout(self.objs, self.units, ["A", "B", "C"], 2))
