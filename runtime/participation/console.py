"""Minimal occupant interface. Use python -m participation.console for one choice.

The interface does not pick a response or fabricate occupancy: the person at
this console must choose. The executable outputs JSON, not an MP4.
"""
from .space import ParticipationSpace,Choice,UnresolvedOffer,InvalidChoice
import json
from pathlib import Path


def main():
    space=ParticipationSpace();space.attach()
    offer=space.offer(time=0,actor='visitor',public_slot=2,action='use')
    print('Open offer:', json.dumps(offer.__dict__,indent=2))
    print('Enter nothing to leave the space open. No default choice.')
    occupant=input('Participant identification: ').strip()
    if not occupant:
        print('Unresolved: no change made.');return
    outcome=input('Choice (accept, redirect, defer, decline): ').strip()
    target=input('Redirect to (object/path) or blank: ').strip() if outcome=='redirect' else None
    try:
        space.choose(Choice(offer.id,occupant,outcome,target))
    except (UnresolvedOffer,InvalidChoice) as exc:
        print(f'No change: {exc}');return
    p=Path('participation_record.json')
    p.write_text(json.dumps(space.ledger(),indent=2,ensure_ascii=False))
    print(f'Recorded choice -> {p}')

if __name__=='__main__': main()
