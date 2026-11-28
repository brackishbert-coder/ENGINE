"""Pawn-E participation space: open choice, not a machine-making machine.

State-changing decisions are supplied by an occupant, never sampled, predicted,
selected by an LLM, inferred from assets, or resolved by a fallback policy.
The space is open by default. It can remain open indefinitely. Neither the
Object nor Path algorithm is changed or invoked by the observation layer.

Offers are potential transitions. A Choice is an explicit external event.
A completed ledger preserves chosen history, not a claim that it was inevitable.
"""
from __future__ import annotations
from dataclasses import asdict, dataclass
from typing import Callable, Any
import hashlib
import json

OBJECT, PATH, INSIDE = 'object', 'path', 'inside'


class UnresolvedOffer(RuntimeError):
    pass


class InvalidChoice(ValueError):
    pass


def canonical(obj) -> str:
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(',', ':'))


def digest(obj) -> str:
    return hashlib.sha256(canonical(obj).encode('utf-8')).hexdigest()


@dataclass(frozen=True)
class Offer:
    id: str
    time: float
    actor: str
    public_slot: int
    appeared_as: str
    action: str
    payload: str
    options: tuple[str, ...]  # options describe allowed continuations, NOT a selection


@dataclass(frozen=True)
class Choice:
    offer_id: str
    occupant: str
    outcome: str  # accept, redirect, defer, decline
    target: str | None = None
    note: str = ''


@dataclass(frozen=True)
class ParticipationEvent:
    sequence: int
    offer: dict
    choice: dict
    executor: str | None
    before_slots: dict
    after_slots: dict
    change: dict | None
    previous_hash: str
    event_hash: str


class ParticipationSpace:
    """Opt-in runtime adapter that does not preoccupy the space.

    Supported slots and callbacks are host supplied, not generated here.
    The first three public housings are the historic Object, Path, Inside set.
    Participation is not restricted to humans, nor does this API appoint any
    specific machine to be an occupant. No occupant is installed by default.

    The supplied fallback is deliberately NONE. An offer remains unresolved
    without an explicit Choice. Participants may defer or decline indefinitely.
    """
    def __init__(self, *, callback_by_identity: dict[str, Callable] | None = None,
                 identities: tuple[str, ...] = (OBJECT, PATH, INSIDE),
                 observe_change: Callable | None = None):
        if len(identities) != 3 or len(set(identities)) != 3:
            raise ValueError('three stable machine identities required')
        self.initial_slots = {i: v for i, v in enumerate(identities)}
        self.slots = self.initial_slots.copy()
        self.callbacks = dict(callback_by_identity or {})
        self.observe_change = observe_change
        self.attached = False
        self.pending: dict[str, Offer] = {}
        self.events: list[ParticipationEvent] = []
        self._counter = 0
        self._tip = '0'*64

    def attach(self):
        self.attached = True

    def detach(self):
        self.attached = False
        self.slots = self.initial_slots.copy()
        self.pending.clear()

    def offer(self, *, time: float, actor: str, public_slot: int, action: str, payload: str = '') -> Offer:
        if not self.attached:
            raise RuntimeError('participation module detached; original host runs unchanged')
        if public_slot not in self.slots:
            raise ValueError('unknown public slot')
        self._counter += 1
        appeared = self.slots[public_slot]
        # Only when Inside is presented are substitutions made available.
        options = ('accept', 'redirect', 'defer', 'decline') if appeared == INSIDE else ('accept', 'defer', 'decline')
        raw = {'ordinal':self._counter,'time':time,'actor':actor,'slot':public_slot,
               'appeared':appeared,'action':action,'payload':payload,'tip':self._tip}
        offer = Offer(digest(raw)[:20], time, actor, public_slot, appeared, action, payload, options)
        self.pending[offer.id] = offer
        return offer

    def choose(self, choice: Choice) -> dict[str, Any]:
        if not self.attached:
            raise RuntimeError('module detached')
        if choice.offer_id not in self.pending:
            raise UnresolvedOffer('no pending offer for this choice')
        offer = self.pending[choice.offer_id]
        if not choice.occupant or not choice.occupant.strip():
            raise InvalidChoice('occupant must explicitly identify itself')
        if choice.outcome not in offer.options:
            raise InvalidChoice('outcome not offered')
        if choice.outcome == 'redirect':
            if offer.appeared_as != INSIDE or choice.target not in (OBJECT, PATH):
                raise InvalidChoice('redirect requires Inside offer and one original neighbor')
        elif choice.target is not None:
            raise InvalidChoice('only redirects have a target')
        if offer.appeared_as != self.slots[offer.public_slot]:
            raise InvalidChoice('visible machine changed while offer was pending; reopen offer')
        before = self.slots.copy()
        executor = None
        change = None
        if choice.outcome == 'accept':
            executor = offer.appeared_as
        elif choice.outcome == 'redirect':
            executor = choice.target
            neighbor_slot = next(s for s,v in self.slots.items() if v == executor)
            self.slots[offer.public_slot], self.slots[neighbor_slot] = self.slots[neighbor_slot], self.slots[offer.public_slot]
            # The host may render this recorded change on its 2-D world sheet.
            # No world objects are fabricated inside this generic layer.
            change = {'type':'public-slot-exchange','at':offer.time,'a':offer.public_slot,
                      'b':neighbor_slot,'from':offer.appeared_as,'to':executor,
                      'town_change':'host-defined'}
        # defer/decline leave all slots as they were; defer keeps the offer open
        result = None
        if executor is not None and executor in self.callbacks:
            # Only explicit callback injection can run real machine code.
            # If execution fails, do not commit a swap or claim success.
            try:
                result = self.callbacks[executor](offer)
            except Exception:
                self.slots = before
                raise
        event_data = {'sequence':len(self.events), 'offer':asdict(offer),
                      'choice':asdict(choice), 'executor':executor,
                      'before_slots':before,'after_slots':self.slots.copy(),
                      'change':change,'previous_hash':self._tip}
        h = digest(event_data)
        self.events.append(ParticipationEvent(event_hash=h,**event_data))
        self._tip = h
        if choice.outcome != 'defer':
            del self.pending[offer.id]
        if change is not None and self.observe_change is not None:
            self.observe_change(dict(change), self.events[-1])
        return {'executor':executor, 'result':result,'change':change,'record':self.events[-1]}

    def snapshot(self) -> dict:
        return {'attached':self.attached,'slots':self.slots.copy(),
                'open_offers':[asdict(v) for v in self.pending.values()],
                'event_count':len(self.events),'event_hash':self._tip}

    def ledger(self) -> dict:
        return {'format':'pawne-participation-v1','initial_slots':self.initial_slots.copy(),
                'events':[asdict(e) for e in self.events], 'final_hash':self._tip,
                'unresolved':[asdict(v) for v in self.pending.values()]}

    @staticmethod
    def verify_ledger(ledger: dict) -> bool:
        tip='0'*64
        for n,e in enumerate(ledger['events']):
            if e['sequence'] != n or e['previous_hash'] != tip:
                return False
            fields = {k:v for k,v in e.items() if k != 'event_hash'}
            if digest(fields) != e['event_hash']:
                return False
            tip = e['event_hash']
        return tip == ledger['final_hash']

    @staticmethod
    def slots_at(ledger:dict, time:float) -> dict:
        slots = {int(k):v for k,v in ledger['initial_slots'].items()}
        for e in ledger['events']:
            if e['offer']['time'] > time:
                continue
            change=e['change']
            if change and change['type']=='public-slot-exchange':
                a,b=change['a'],change['b']
                slots[a],slots[b]=slots[b],slots[a]
        return slots
