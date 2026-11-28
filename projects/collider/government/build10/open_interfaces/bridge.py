"""Open proposals -> optional human/other participant-chosen Pawn-E events.

No mapping is automatically inferred, ranked, or resolved. A player supplies a
specific proposal id and an explicit Choice; choices remain independent from
source interpretations. The actual executor is recorded by ParticipationSpace.
"""
from dataclasses import dataclass
from typing import Any
from participation.space import ParticipationSpace, Choice
from .contracts import ProposalRegistry, InterfaceError

@dataclass(frozen=True)
class Adopted:
    proposal_id: str
    offer_id: str
    occupant: str
    outcome: str
    executor: str | None
    record_hash: str

class PawnEOpenBridge:
    def __init__(self, proposals: ProposalRegistry, space: ParticipationSpace):
        self.proposals, self.space = proposals, space
        self.adoptions: list[Adopted] = []
        self.world_additions: list[dict[str, Any]] = []

    def present(self, proposal_id: str, *, actor: str, public_slot: int, action: str = 'consider'):
        proposal = next((p for p in self.proposals.proposed() if p.id == proposal_id), None)
        if proposal is None: raise InterfaceError('unknown proposal')
        # Description not treated as machine instructions.
        o = self.space.offer(time=proposal.at if proposal.at is not None else 0,
                             actor=actor, public_slot=public_slot, action=action,
                             payload=proposal.id)
        return o

    def choose(self, proposal_id: str, choice: Choice):
        offer = self.space.pending.get(choice.offer_id)
        if offer is None or offer.payload != proposal_id:
            raise InterfaceError('choice does not reference the presented proposal')
        result = self.space.choose(choice)
        event = result['record']
        self.adoptions.append(Adopted(proposal_id, choice.offer_id, choice.occupant,
                                      choice.outcome, result['executor'], event.event_hash))
        return result

    def add_to_town(self, *, proposal_id: str, approved_by: str, place: dict, 
                    starts_at: float, ends_at: float):
        """A host/participant explicitly supplies the *actual* 2-D map object.
        No free-form proposal is ever treated as rendered geometry by itself.
        """
        if not approved_by or not any(a.proposal_id == proposal_id and a.occupant == approved_by and a.outcome in ('accept','redirect')
                                      for a in self.adoptions):
            raise InterfaceError('town change requires actual approved adoption')
        if not (starts_at < ends_at) or 'x' not in place or 'y' not in place or 'id' not in place:
            raise InterfaceError('town addition requires identity, coordinates, lifespan')
        if not all(isinstance(place[k], (int, float)) for k in ('x','y')):
            raise InterfaceError('map coordinates must be numeric')
        change = {**place, 'starts_at':starts_at, 'ends_at':ends_at,
                  'source_proposal':proposal_id, 'approved_by':approved_by}
        self.world_additions.append(change)
        return dict(change)

    def ledger(self):
        from dataclasses import asdict
        return {'proposals':self.proposals.provenance(),
                'decisions':self.space.ledger(),
                'adoptions':[asdict(a) for a in self.adoptions],
                'world_additions':list(self.world_additions)}
