# HIGH-LEVEL, OUT-OF-SYSTEM WORK
"""The engine package must hold no hard-coded paths and no personal names."""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PATHS = [r"/ho" + "me/", r"/m" + "nt/", r"/tm" + "p/", r"/Us" + "ers/", r"[A-Za-z]:\\\\", r"upl" + "oads"]
NAMES = ["Sch" + "acht", "Wes" + "ley", "Car" + "rot", "Spar" + "kle", "Teem" + "ing", "Pawn" + "ee"]
TEXT = {".py", ".md", ".json", ".txt", ".cfg", ".toml"}


class CleanPackage(unittest.TestCase):
    def files(self):
        for p in ROOT.rglob("*"):
            if p.is_file() and p.suffix in TEXT and "__pycache__" not in p.parts and p.name != Path(__file__).name \
                    and "LICENSE" not in p.name:
                yield p

    def hits(self, pats):
        rx = re.compile("|".join(pats))
        return [f"{p.relative_to(ROOT)}:{n}" for p in self.files()
                for n, line in enumerate(p.read_text(encoding="utf-8", errors="ignore").splitlines(), 1) if rx.search(line)]

    def test_no_hard_coded_paths(self):
        self.assertEqual(self.hits(PATHS), [])

    def test_no_personal_names(self):
        self.assertEqual(self.hits(NAMES), [])


if __name__ == "__main__":
    unittest.main()
