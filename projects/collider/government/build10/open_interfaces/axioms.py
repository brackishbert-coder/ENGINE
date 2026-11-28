"""Axiom declarations are an open catalog; recording is not enforcement or endorsement."""
from dataclasses import dataclass, asdict

@dataclass(frozen=True)
class Axiom:
    key: str
    author: str
    text: str
    supersedes: tuple[str, ...] = ()  # recorded claim, not automatic precedence

class AxiomBook:
    def __init__(self): self.entries = []
    def add(self, axiom: Axiom):
        if not axiom.key or not axiom.author or not axiom.text:
            raise ValueError('axiom must have key, author, text')
        # Duplicate names and contradictions ARE ALLOWED and exposed.
        self.entries.append(axiom)
    def claims(self, key: str): return tuple(a for a in self.entries if a.key == key)
    def ledger(self): return [asdict(a) for a in self.entries]
