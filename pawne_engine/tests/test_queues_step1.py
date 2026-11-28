# HIGH-LEVEL, OUT-OF-SYSTEM WORK
import json, tempfile, unittest
from pawne_engine.queues import ledger
from pawne_engine.queues.script import load_script


class TestStep1(unittest.TestCase):
    def test_ledger_marks_who_decided(self):
        f = tempfile.NamedTemporaryFile("w", suffix=".json", delete=False); json.dump([{"id": "D1", "by": "OWNER", "text": "a rule"}], f); f.close()
        ledger.load(f.name); e = ledger.export(); self.assertEqual(e[0]["by"], "OWNER")
        with self.assertRaises(ValueError):
            ledger.add("D1", "OWNER", "again")
        with self.assertRaises(ValueError):
            ledger.add("X1", "SOMEONE", "not a kind")

    def test_script_stages_only(self):
        f = tempfile.NamedTemporaryFile("w", suffix=".json", delete=False)
        json.dump({"meetings": [{"time": 9, "workers": ["#ZRO", "#io+"], "place": "Duck Pond"}, {"time": 3, "workers": ["#ONE", "#TRASH", "#io-"], "place": "Library"}]}, f); f.close()
        s = load_script(f.name, {"Duck Pond", "Library"})
        self.assertEqual([m["time"] for m in s], [3.0, 9.0]); self.assertEqual(s[1]["workers"], ["#ZRO", "#io+"])
        self.assertEqual(set(s[0]), {"index", "time", "workers", "place"})

    def test_script_refuses_bad_meetings(self):
        for bad in ({"time": 1, "workers": ["#ZRO"], "place": "Library"}, {"time": 1, "workers": ["#ZRO", "#X"], "place": "Library"}, {"time": 1, "workers": ["#ZRO", "#ONE"], "place": "Moon"}):
            f = tempfile.NamedTemporaryFile("w", suffix=".json", delete=False); json.dump({"meetings": [bad]}, f); f.close()
            with self.assertRaises(ValueError):
                load_script(f.name, {"Library"})
