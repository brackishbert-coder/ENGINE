"""Finite glyph mismatch protocol for the Sheet Engine (Number 3).

A set of declared observations is compared to an explicit candidate table.
When no candidate satisfies all declarations, the engine emits a witness and
an *unresolved* offer. A participant may expand the candidate table (A),
revise declarations (B), or continue (C) and append a new, non-consuming mark.
No interpretation, mark, or option is selected automatically.

An appended mark is evidence of an unresolved mismatch, NOT a fabricated
solution, candidate, image, semantic label, or replacement for the original.
"""
from __future__ import annotations

from dataclasses import dataclass, asdict
from hashlib import sha256
import json
from typing import Any, Mapping


def _canonical(value: Any) -> str:
    return json.dumps(value, ensure_ascii=True, sort_keys=True, separators=(',', ':'), allow_nan=False)


def _digest(value: Any) -> str:
    return sha256(_canonical(value).encode('utf-8')).hexdigest()


def _validated_mapping(obj: Mapping, label: str) -> dict[str, Any]:
    if not isinstance(obj, Mapping) or not obj:
        raise ValueError(f'{label} must be a nonempty mapping')
    if any(not isinstance(k, str) or not k for k in obj):
        raise ValueError(f'{label} keys must be nonempty strings')
    out = dict(obj)
    # Normalize tuples to JSON arrays, avoiding false mismatches across adapters.
    return json.loads(_canonical(out))


@dataclass(frozen=True)
class FitWitness:
    candidate: str
    mismatched_readers: tuple[str, ...]


@dataclass(frozen=True)
class Offer:
    offer_id: str
    status: str
    declarations: dict[str, Any]
    candidate_ids: tuple[str, ...]
    fitting_candidates: tuple[str, ...]
    witnesses: tuple[FitWitness, ...]
    options: tuple[str, ...]
    input_digest: str

    @property
    def mismatch(self) -> bool:
        return not self.fitting_candidates


@dataclass(frozen=True)
class GlyphMark:
    mark_id: str
    source_offer_id: str
    declarations_digest: str
    candidate_table_digest: str
    witnesses: tuple[FitWitness, ...]
    author: str
    annotation: str
    status: str = 'unresolved'


class GlyphMismatchEngine:
    """Mutable history, immutable observations/marks. No automatic choice.

    A candidate supplies observed output for every reader declared in an offer.
    Other candidate fields are allowed. The original candidate table is never
    overwritten by `continue` (C); resubmitting a revision is explicit.
    """
    def __init__(self, candidates: Mapping[str, Mapping[str, Any]]):
        if not isinstance(candidates, Mapping) or not candidates:
            raise ValueError('candidate pool must be nonempty')
        self.candidates = {}
        for cid, values in candidates.items():
            if not isinstance(cid, str) or not cid:
                raise ValueError('candidate ids must be nonempty strings')
            self.candidates[cid] = _validated_mapping(values, f'candidate {cid}')
        self._initial_digest = _digest(self.candidates)
        self.offers: dict[str, Offer] = {}
        self.mark_records: list[GlyphMark] = []
        self.events: list[dict[str, Any]] = []
        self._counter = 0

    def propose(self, declarations: Mapping[str, Any]) -> Offer:
        requested = _validated_mapping(declarations, 'declarations')
        witnesses = []
        fits = []
        for cid, measurements in self.candidates.items():
            mismatches = tuple(r for r, value in requested.items()
                               if r not in measurements or measurements[r] != value)
            witnesses.append(FitWitness(cid, mismatches))
            if not mismatches:
                fits.append(cid)
        self._counter += 1
        oid = f'offer-{self._counter:04d}'
        input_digest = _digest({'declarations': requested, 'candidates': self.candidates})
        offer = Offer(oid, 'open', requested, tuple(self.candidates), tuple(fits),
                      tuple(witnesses), ('A:expand_candidates', 'B:revise_observations', 'C:continue')
                      if not fits else ('C:continue',), input_digest)
        self.offers[oid] = offer
        self.events.append({'event': 'proposed', 'offer_id': oid, 'input_digest': input_digest,
                            'fitting_candidates': list(fits), 'mismatch': offer.mismatch})
        return offer

    def add_candidates(self, source_offer_id: str, additions: Mapping[str, Mapping[str, Any]], author: str) -> Offer:
        """Option A: an explicit, attributed candidate-pool expansion and fresh offer."""
        self._open_mismatch(source_offer_id)
        self._author(author)
        if not isinstance(additions, Mapping) or not additions:
            raise ValueError('new candidates required')
        if set(additions) & set(self.candidates):
            raise ValueError('existing candidate cannot be overwritten')
        new = {}
        for cid, values in additions.items():
            if not isinstance(cid, str) or not cid:
                raise ValueError('candidate ids must be nonempty strings')
            new[cid] = _validated_mapping(values, f'candidate {cid}')
        self.candidates.update(new)
        self.events.append({'event': 'A:expand_candidates', 'parent_offer': source_offer_id,
                            'author': author, 'added_candidate_ids': list(new)})
        return self.propose(self.offers[source_offer_id].declarations)

    def revise_observations(self, source_offer_id: str, declarations: Mapping[str, Any], author: str) -> Offer:
        """Option B: submit new declarations, leaving the previous offer unaltered."""
        self._open_mismatch(source_offer_id)
        self._author(author)
        new = _validated_mapping(declarations, 'revised declarations')
        self.events.append({'event': 'B:revise_observations', 'parent_offer': source_offer_id,
                            'author': author, 'declarations_digest': _digest(new)})
        return self.propose(new)

    def continue_with_mark(self, source_offer_id: str, author: str, annotation: str = '') -> GlyphMark:
        """Option C: add an unresolved glyph mark to the ledger, without resolving it.

        Caller must deliberately supply an author and source offer. Mark's
        existence records mismatch evidence; it does not execute a transition.
        """
        offer = self._open_mismatch(source_offer_id)
        self._author(author)
        if not isinstance(annotation, str):
            raise TypeError('annotation must be text')
        mid = f'mark-{len(self.mark_records)+1:04d}'
        mark = GlyphMark(mid, offer.offer_id, _digest(offer.declarations),
                         offer.input_digest, offer.witnesses, author, annotation)
        self.mark_records.append(mark)
        self.events.append({'event': 'C:continue', 'offer_id': source_offer_id,
                            'mark_id': mid, 'author': author, 'status': 'unresolved'})
        return mark

    def _author(self, author: str) -> None:
        if not isinstance(author, str) or not author.strip():
            raise ValueError('a nonempty participant author is required')

    def _open_mismatch(self, oid: str) -> Offer:
        if oid not in self.offers:
            raise KeyError('unknown offer')
        offer = self.offers[oid]
        if not offer.mismatch:
            raise ValueError('no mismatch; cannot create a mismatch mark')
        return offer

    def report(self) -> dict[str, Any]:
        return {'schema': 'pawne.glyph-mismatch.v1', 'initial_pool_digest': self._initial_digest,
                'current_pool_digest': _digest(self.candidates),
                'offers': [asdict(o) for o in self.offers.values()],
                'marks': [asdict(m) for m in self.mark_records],
                'events': [dict(e) for e in self.events],
                'note': 'No automatic candidate, meaning, participant choice, or transition is created.'}

    def save_report(self, path):
        from pathlib import Path
        Path(path).write_text(json.dumps(self.report(), indent=2, ensure_ascii=True), encoding='utf-8')


def from_image_observations(observations: Mapping[str, Mapping[str, Any]]) -> GlyphMismatchEngine:
    """Adapt Number 2 `observe`: reader -> state -> observation, without pixels.

    Every candidate state must appear for each reader; only explicit observed
    values cross this boundary. No path, file or image is needed by the engine.
    """
    if not isinstance(observations, Mapping) or not observations:
        raise ValueError('at least one reader observation map is required')
    ids = None
    candidates: dict[str, dict[str, Any]] = {}
    for reader, values in observations.items():
        if not isinstance(reader, str) or not reader or not isinstance(values, Mapping) or not values:
            raise ValueError('invalid reader observation map')
        if ids is None:
            ids = tuple(values)
        if set(values) != set(ids):
            raise ValueError('each reader must observe the same image states')
        for cid, raw in values.items():
            # JSON output supports tuple observations from Number 2, normalizing to arrays
            value = json.loads(_canonical(raw))
            candidates.setdefault(cid, {})[reader] = value
    return GlyphMismatchEngine(candidates)
