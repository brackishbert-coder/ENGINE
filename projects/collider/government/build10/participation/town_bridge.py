"""Optional non-destructive bridge from recorded participant choices to town sheet.

A host owns artistic decisions and actual gameplay consequences. This bridge
returns event facts and only those world changes supplied by the host. No
song/data/art interpreter, no invented world outcomes, no auto-choice.
"""
from .space import ParticipationSpace


def visible_transitions(ledger: dict, time: float) -> list[dict]:
    if not ParticipationSpace.verify_ledger(ledger):
        raise ValueError('invalid or modified event ledger')
    return [dict(e['change'], event_hash=e['event_hash'],
                 chosen_by=e['choice']['occupant'])
            for e in ledger['events']
            if e['change'] is not None and e['offer']['time'] <= time]


def world_at(base_objects: list[dict], host_additions: list[dict], *, time: float) -> list[dict]:
    """Only caller-supplied changes count as actual additions in Pawn-E."""
    return [dict(x) for x in base_objects] + [dict(x) for x in host_additions
            if x.get('starts_at',0) <= time < x.get('ends_at',float('inf'))]
