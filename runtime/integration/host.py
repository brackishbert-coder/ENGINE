"""Live Pawn-E encounter adapter, explicit input only; no actor interpreted as player.

This module is called by sim2.py at its actual conversation-creation boundary
and can also inspect previously recorded official lines.json meetings.
"""
from __future__ import annotations
import json
from pathlib import Path
from participation.space import ParticipationSpace, Choice
from participation.town_bridge import world_at
from registry.book import Registry
from remainder import RemainderContainer
from extension.cycle import ExtensionWorkspace

TAGS = ('#io+', '#io-', '#ONE', '#ZRO', '#TRASH')

class LivePawnE:
    def __init__(self, *, choices=None, callbacks=None):
        self.space = ParticipationSpace(callback_by_identity=callbacks or {})
        self.space.attach()
        self.registry = Registry.load(Path(__file__).parents[1] / 'registry' / 'axioms.json')
        self.remainder = RemainderContainer()
        self.workspace = ExtensionWorkspace(self.remainder)
        self.choices = dict(choices or {})  # keyed by conversation ordinal, supplied externally
        self.meetings = []
        self.additions = []

    def encounter(self, *, conversation_index, time, pair, location, midpoint):
        """Actual meeting, actual character identities; optional participant choice.

        With no choice specified, the offer remains open. Every requested world
        addition requires the same explicit occupant and accepted adoption.
        """
        if len(pair) != 2 or any(not isinstance(i, int) or i not in range(5) for i in pair):
            raise ValueError('must identify two actual Pawn-E walkers')
        if len(midpoint) != 2 or not all(isinstance(v,(int,float)) for v in midpoint):
            raise ValueError('meeting must have two real town coordinates')
        if any(m['conversation_index'] == conversation_index for m in self.meetings):
            raise ValueError('duplicate meeting')
        # Public selection is itself a participant/host supplied property, not
        # derived from a character name or the presence of a machine.
        entry = self.choices.get(str(conversation_index))
        slot = int(entry.get('public_slot',2)) if entry else 2
        actor = ' + '.join(TAGS[i] for i in pair)
        offer = self.space.offer(time=float(time),actor=actor,public_slot=slot,
                                 action='inspect',payload=f'meeting:{conversation_index}:{location}')
        record = {'conversation_index':conversation_index, 'time':float(time),
                  'characters':list(pair), 'character_tags':[TAGS[i] for i in pair],
                  'place':str(location),'midpoint':list(map(float,midpoint)),
                  'offer_id':offer.id,'decision':'unresolved'}
        if entry:
            # No default occupant or automatic result. The choice tape is
            # authored evidence, and failures are not silently swallowed.
            choice = Choice(offer_id=offer.id, occupant=entry['occupant'],
                            outcome=entry['outcome'],target=entry.get('target'),
                            note=entry.get('note',''))
            result = self.space.choose(choice)
            record.update(decision=entry['outcome'], actual_executor=result['executor'],
                          decision_hash=result['record'].event_hash)
            place = entry.get('town_addition')
            if place is not None:
                if entry['outcome'] not in ('accept','redirect'):
                    raise ValueError('world additions require an accepted/redirected choice')
                if not isinstance(place,dict) or not {'id','kind','duration'} <= place.keys():
                    raise ValueError('explicit place needs id, kind, duration')
                duration = float(place['duration'])
                if not 0 < duration <= 1200:
                    raise ValueError('duration out of bounds')
                x,y=midpoint
                obj={'id':str(place['id']),'kind':str(place['kind']),
                     'x':float(x),'y':float(y),'starts_at':float(time),
                     'ends_at':float(time)+duration,
                     'origin_meeting':conversation_index,'approved_by':entry['occupant'],
                     'decision_hash':result['record'].event_hash}
                self.additions.append(obj)
        self.meetings.append(record)
        return record

    def snapshot(self, at):
        return {'time':at,'slots':ParticipationSpace.slots_at(self.space.ledger(),at),
                'world_additions':world_at([],self.additions,time=at),
                'open_offers':[o for o in self.space.ledger()['unresolved'] if o['time'] <= at]}

    def export(self):
        return {'format':'pawne.live-integration.v1','axioms':self.registry.ledger(),
                'meetings':self.meetings,'participation':self.space.ledger(),
                'world_additions':self.additions,'remainder':self.remainder.export(),
                'extension_workspace':self.workspace.export_copies()}

    def save(self, path):
        p=Path(path);p.parent.mkdir(parents=True,exist_ok=True)
        p.write_text(json.dumps(self.export(),indent=2,ensure_ascii=False)+'\n',encoding='utf-8')


def replay_original_lines(path, *, choices=None):
    """Use actual recorded official episode speakers/meeting times.

    The official lines file lacks the exact pair midpoint, so positions are
    deliberately absent and no map additions can be authorized by this route.
    """
    lines=json.loads(Path(path).read_text(encoding='utf-8'))
    groups={}
    for line in lines:
        if line.get('convo') is None or line.get('rev'):continue
        groups.setdefault(line['convo'],[]).append(line)
    host=LivePawnE(choices=choices)
    for i, parts in sorted(groups.items()):
        speakers=list(dict.fromkeys(l['spk'] for l in parts))
        if len(speakers)!=2:continue
        # Exact meeting times/identities from official recorded lines.
        # Coordinate placeholders are not allowed, so offers are created
        # directly with explicit replay provenance instead of fake geometry.
        t=min(l['t'] for l in parts)
        entry=host.choices.get(str(i))
        slot=int(entry.get('public_slot',2)) if entry else 2
        offer=host.space.offer(time=t,actor=' + '.join(TAGS[k] for k in speakers),
                              public_slot=slot,action='inspect',payload=f'official-lines-conversation:{i}')
        record={'conversation_index':i,'time':t,'characters':speakers,
                'character_tags':[TAGS[k] for k in speakers],
                'place':None,'midpoint':None,'offer_id':offer.id,
                'decision':'unresolved','source':'official lines.json'}
        if entry:
            if entry.get('town_addition'):raise ValueError('official lines have no world coordinates; cannot add geometry')
            result=host.space.choose(Choice(offer.id,entry['occupant'],entry['outcome'],entry.get('target'),entry.get('note','')))
            record.update(decision=entry['outcome'],actual_executor=result['executor'],decision_hash=result['record'].event_hash)
        host.meetings.append(record)
    return host
