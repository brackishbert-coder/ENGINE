"""One assembly of existing interfaces. Never makes a default participant choice."""
from pathlib import Path
from integration.host import LivePawnE
from open_interfaces.contracts import ProposalRegistry
from open_interfaces.bridge import PawnEOpenBridge
from heuristics.wrapper import HeuristicWrapper, from_axiom_ledger

class PawnEAssembly:
    def __init__(self, *, choices=None, callbacks=None):
        self.host = LivePawnE(choices=choices, callbacks=callbacks)
        self.axioms = self.host.registry
        # Copy into a non-enforcing cultural view; original registry remains authoritative AS A RECORD only.
        self.heuristics = from_axiom_ledger([{'key': e.key, 'text': e.text, 'author': e.origin} for e in self.axioms.entries()])
        self.weather = self.heuristics.attach(self.host)
        self.proposals = ProposalRegistry()
        self.interpretation = PawnEOpenBridge(self.proposals, self.host.space)
        self.remainder = self.host.remainder
        self.extensions = self.host.workspace
    def detach_weather(self):
        self.weather = None
        return self.host
    def export(self):
        return {'assembly_format':'pawne.assembly.v1','runtime': self.host.export(),
                'heuristics':self.heuristics.ledger(),
                'interpretations':self.interpretation.ledger(),
                'weather_attached':self.weather is not None}
