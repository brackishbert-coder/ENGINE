# HIGH-LEVEL, OUT-OF-SYSTEM WORK
"""The decision ledger. Every rule a project sets is recorded with who made it: OWNER (the project owner's decision), CHOICE (a mechanism
the builder had to pick, the plainest one with no opinion about the outcome), OPEN or PARKED. The decisions themselves belong to the
project, not to the engine: they live in a JSON file in the project folder ([{"id", "by", "text"}, ...]), named by --ledger or the
PAWNE_LEDGER environment variable. A run writes the ledger into its record."""
import json, os

DECISIONS = []


def load(path=None):
    path = path or os.environ.get("PAWNE_LEDGER")
    DECISIONS.clear()
    if path:
        for d in json.load(open(path, encoding="utf-8")):
            DECISIONS.append((d["id"], d["by"], d["text"]))
    return DECISIONS


def export():
    return [{"id": i, "by": by, "text": t} for i, by, t in DECISIONS]


def add(id_, by, text):
    if by not in ("OWNER", "CHOICE", "OPEN", "PARKED"):
        raise ValueError("by must be OWNER, CHOICE, OPEN or PARKED")
    if any(d[0] == id_ for d in DECISIONS):
        raise ValueError("decision ids are not reused")
    DECISIONS.append((id_, by, text))
