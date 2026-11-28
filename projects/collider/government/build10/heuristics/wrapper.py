"""Optional, non-enforcing cultural overlay. Does not import or mutate Pawn-E internals."""
from dataclasses import dataclass, asdict
from typing import Iterable

@dataclass(frozen=True)
class Heuristic:
    number: int
    text: str
    source: str = 'documented'
    source_edition: str = 'Pawn-E historical axioms'
    note: str = ''

class HeuristicWrapper:
    """One-way view: source material becomes a heuristic *copy*, never an enforcement rule."""
    def __init__(self, entries: Iterable[Heuristic] = ()): self._entries = list(entries)
    def add(self, entry: Heuristic):
        if not isinstance(entry, Heuristic) or entry.number <= 0 or not entry.text.strip():
            raise ValueError('numbered heuristic with text required')
        self._entries.append(entry) # Duplicate numbering and contradictions are retained.
    def view(self): return tuple(self._entries)
    def ledger(self): return [asdict(entry) for entry in self._entries]
    def statements(self): return tuple(f'Heuristic {x.number}: {x.text}' for x in self._entries)
    def attach(self, host):
        """Returns an attachable passive view; host's state is never changed."""
        return AttachedHeuristics(host, self)

@dataclass(frozen=True)
class AttachedHeuristics:
    host: object
    wrapper: HeuristicWrapper
    def list(self): return self.wrapper.view()
    def detach(self): return self.host


def from_axiom_ledger(ledger):
    """Copy any AxiomBook-compatible ledger without touching the source.

    Axiom key may be e.g. '16', 'axiom-16', or an arbitrary identifier.
    Arbitrary identifiers receive their appearance-order index and original key in note.
    """
    import re
    w = HeuristicWrapper()
    for i, item in enumerate(ledger, 1):
        original_key = str(item['key'])
        match = re.search(r'(?<!\d)(\d+)(?!\d)', original_key)
        number = int(match.group(1)) if match else i
        w.add(Heuristic(number, item['text'], source='verbatim-ledger-copy', note=f'key={original_key}; author={item.get("author", "unknown")}'))
    return w
