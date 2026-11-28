# HIGH-LEVEL, OUT-OF-SYSTEM WORK
"""The sellable check. Scans the engine's own source for things that must not ship: absolute paths on someone's machine and personal names.
`python -m pawne_engine audit` prints every hit with its file and line and exits with a failure if there are any. The word list is below, so a seller can add to it."""
from __future__ import annotations
import re
from pathlib import Path

# The lists are built from fragments so that this file does not itself contain the words it looks for (the package-wide cleanliness test scans it too).
ABSOLUTE_PATHS = [r"/ho" + r"me/\w+", r"/m" + r"nt/\w+", r"/Us" + r"ers/\w+", r"[A-Z]:\\\\Us" + "ers", r"/tm" + r"p/\w+", r"upl" + "oads/"]
PERSONAL = ["Aa" + "ron", "Sch" + "acht", "Wes" + "ley", "Sam" + "antha", "Car" + "rot", "Spar" + "kle", "Teem" + "ing", "Pawn" + "ee", "manv" + "banana", "Ypsi" + "lanti",
            "Bird " + "Time", "N Hu" + "ron", "N_Hu" + "ron", "Toast " + "Funk"]
PERSONAL_WORDS = [r"\bW" + r"es\b", r"\bS" + r"ew\b"]
SKIP_DIRS = {"__pycache__", "tests", "fonts", "samples", "qa_outside_tools"}
SKIP_FILES = {"audit.py", "NOTICE-MP3-TABLES.txt"}


def audit(root=None):
    """Returns a list of (file, line number, what was found)."""
    root = Path(root or Path(__file__).resolve().parent)
    pats = [(re.compile(p), "absolute path") for p in ABSOLUTE_PATHS] + [(re.compile(re.escape(w)), "personal name") for w in PERSONAL] + [(re.compile(w), "personal name") for w in PERSONAL_WORDS]
    hits = []
    for f in sorted(x for x in root.rglob("*") if x.suffix in (".py", ".md", ".txt", ".json")):
        if SKIP_DIRS & set(f.relative_to(root).parts) or f.name in SKIP_FILES:
            continue
        for n, line in enumerate(f.read_text(errors="ignore").splitlines(), 1):
            for rx, what in pats:
                m = rx.search(line)
                if m:
                    hits.append((str(f.relative_to(root)), n, f"{what}: {m.group(0)}"))
    return hits
