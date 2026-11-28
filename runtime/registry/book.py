"""Source-aware, append-only axiom declarations. No automatic enforcement."""
from dataclasses import dataclass, asdict
import json
from pathlib import Path

@dataclass(frozen=True)
class Entry:
    number: int
    key: str
    text: str
    text_status: str
    origin: str
    enforcement: str = "declaration_only"
    open: bool = True
    notes: str = ""

class Registry:
    def __init__(self, entries=()): self._entries = list(entries)
    @classmethod
    def load(cls, path=None):
        p = Path(path) if path else Path(__file__).with_name("axioms.json")
        return cls(Entry(**e) for e in json.loads(p.read_text()))
    def add(self, entry):
        if not isinstance(entry, Entry) or entry.number < 1 or not entry.key or not entry.text:
            raise ValueError("invalid entry")
        # No unique-number constraint: disputes and reordered editions may coexist.
        self._entries.append(entry)
    def entries(self): return tuple(self._entries)
    def matching(self, number): return tuple(x for x in self._entries if x.number==number)
    def ledger(self): return [asdict(x) for x in self._entries]
    def as_heuristics(self):
        # Non-enforcing VIEW only. The axiom original is not edited or renamed.
        return [{"number": e.number, "text": e.text, "source": "axiom-registry-copy",
                 "text_status": e.text_status, "origin": e.origin} for e in self._entries]
    def completion_report(self):
        return {"total":len(self._entries),"partial":[e.number for e in self._entries if e.text_status == "partial"]}
