# HIGH-LEVEL, OUT-OF-SYSTEM WORK
import unittest, tempfile, io, contextlib
from pathlib import Path
from pawne_engine.audit import audit
from pawne_engine.__main__ import main


class TestOneEngine(unittest.TestCase):
    def test_engine_source_is_sellable(self):
        self.assertEqual(audit(), [])

    def test_audit_finds_planted_problems(self):
        with tempfile.TemporaryDirectory() as t:
            Path(t, "a.py").write_text("PATH = '/ho" + "me/someone/music'\n# written for Aa" + "ron\nok = 1\n")
            Path(t, "b.md").write_text("fine\nthe Bird " + "Time 777 song\n")
            found = audit(t)
        self.assertEqual(sorted((f, n) for f, n, _ in found), [("a.py", 1), ("a.py", 2), ("b.md", 2)])

    def test_commands(self):
        for cmd in (["check"], ["modules"], ["audit"], ["help"]):
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                self.assertEqual(main(cmd), 0)
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(main(["nonsense"]), 2)
        with tempfile.TemporaryDirectory() as t:
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                main(["dimensions", "--dims", "3", "--generations", "6", "--out", str(Path(t, "w.wav"))])
            self.assertIn("layers agree with the flat world: True", out.getvalue()); self.assertTrue(Path(t, "w.wav").stat().st_size > 1000)
