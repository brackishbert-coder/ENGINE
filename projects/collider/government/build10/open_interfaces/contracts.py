"""Open interpreter interfaces: contracts, never authoritative interpretation policies.

An interpreter may produce zero/many proposed events. It cannot make a Choice.
The host will not execute a proposal or alter the town merely because it exists.
"""
from __future__ import annotations
from dataclasses import dataclass, field, asdict
from typing import Protocol, Mapping, Any, Iterable
import hashlib, json


def stable(value: Any) -> str:
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(',', ':'))


def hash_obj(value: Any) -> str:
    return hashlib.sha256(stable(value).encode('utf-8')).hexdigest()


@dataclass(frozen=True)
class Source:
    id: str
    kind: str  # audio, structure, art, other
    sha256: str
    uri: str  # relative/local provenance; never loaded implicitly
    owner: str
    label: str = ''


@dataclass(frozen=True)
class InterpretationRequest:
    source: Source
    context: Mapping[str, Any] = field(default_factory=dict)
    # The raw file is intentionally NOT parsed by the host; contributor controls reading.


@dataclass(frozen=True)
class Proposal:
    id: str
    interpreter_id: str
    source_ids: tuple[str, ...]
    kind: str                 # contributor-defined string; no closed set of meanings
    at: float | None          # None means no prescribed time
    payload: Mapping[str, Any]
    explanation: str = ''
    # Proposal has no machine target or executable code slot: cannot bypass the participant.


class Interpreter(Protocol):
    id: str
    def interpret(self, request: InterpretationRequest) -> Iterable[Proposal]: ...


class InterfaceError(ValueError): pass


class ProposalRegistry:
    """Append-only, non-executing catalog of interpretations. No defaults or rankings."""
    def __init__(self):
        self._interps: dict[str, Interpreter] = {}
        self._proposals: list[Proposal] = []
        self._ids: set[str] = set()

    def register(self, interpreter: Interpreter):
        if not getattr(interpreter, 'id', '') or interpreter.id in self._interps:
            raise InterfaceError('nonblank unique interpreter id required')
        if not callable(getattr(interpreter, 'interpret', None)):
            raise InterfaceError('interpreter must define interpret(request)')
        self._interps[interpreter.id] = interpreter

    def submit(self, interpreter_id: str, request: InterpretationRequest) -> tuple[Proposal, ...]:
        if interpreter_id not in self._interps:
            raise InterfaceError('unregistered interpreter')
        # Stage first; no partial submission if malformed.
        proposed = tuple(self._interps[interpreter_id].interpret(request))
        local_ids: set[str] = set()
        for p in proposed:
            if not isinstance(p, Proposal) or not p.id or not p.kind:
                raise InterfaceError('invalid proposal')
            if p.interpreter_id != interpreter_id or request.source.id not in p.source_ids:
                raise InterfaceError('proposal misattributes interpreter/source')
            if p.id in self._ids or p.id in local_ids:
                raise InterfaceError('duplicate proposal')
            local_ids.add(p.id)
            try: stable(asdict(p))
            except (TypeError, ValueError) as exc: raise InterfaceError('proposal not serializable') from exc
        self._proposals.extend(proposed)
        self._ids.update(local_ids)
        return proposed

    def proposed(self): return tuple(self._proposals)
    def provenance(self): return {'registered':tuple(self._interps), 'proposals':[asdict(p) for p in self._proposals]}
