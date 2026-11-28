"""A durable place for unresolved or unassigned material; not a solver.

This deliberately does NOT implement interpretation, matching, expiry, ranking,
execution, resolution, inference, or automatic dispatch. Records can be appended
and exported, never removed or silently updated by this API.
"""
from __future__ import annotations
from dataclasses import dataclass, asdict
from pathlib import Path
import hashlib
import json
import os
import tempfile
from typing import Any

class RemainderError(ValueError):
    pass


def canonical(obj: Any) -> bytes:
    return json.dumps(obj, ensure_ascii=False, sort_keys=True,
                      separators=(',', ':'), allow_nan=False).encode('utf-8')


@dataclass(frozen=True)
class RemainderEntry:
    entry_id: str
    author: str
    kind: str           # participant-defined: unassigned, contradiction, question, etc.
    content: Any        # JSON content or a pointer/hash to material held elsewhere
    source_ids: tuple[str, ...] = ()
    previous_hash: str = ''
    entry_hash: str = ''


class RemainderContainer:
    """Explicitly populated, append-only artifact with a verifiable history.

    A new participant can add material; there are no privileged meanings and no
    API operation that selects or closes an entry. 'Unresolved' is not a queue.
    """
    FORMAT = 'pawne.remainder.v1'

    def __init__(self, entries=()):
        self._entries = list(entries)
        self.verify()

    def leave(self, *, entry_id: str, author: str, kind: str, content: Any,
              source_ids=()) -> RemainderEntry:
        if not all(isinstance(x, str) and x.strip() for x in (entry_id, author, kind)):
            raise RemainderError('id, author, and kind are required')
        if any(e.entry_id == entry_id for e in self._entries):
            raise RemainderError('entry IDs cannot be reused or overwritten')
        if not isinstance(source_ids, (list, tuple)) or not all(isinstance(i,str) for i in source_ids):
            raise RemainderError('source_ids must be a list of identifiers')
        # Snapshot input by serialization: later external mutation cannot alter history.
        frozen_content = json.loads(canonical(content))
        prev = self._entries[-1].entry_hash if self._entries else ''
        base = {'entry_id':entry_id, 'author':author, 'kind':kind,
                'content':frozen_content, 'source_ids':list(source_ids),
                'previous_hash':prev}
        digest = hashlib.sha256(canonical(base)).hexdigest()
        entry = RemainderEntry(entry_id, author, kind, frozen_content,
                               tuple(source_ids), prev, digest)
        self._entries.append(entry)
        return entry

    def entries(self):
        # Return isolated snapshots to avoid callers modifying stored dictionaries.
        return tuple(json.loads(canonical(asdict(e))) for e in self._entries)

    def verify(self):
        prev = ''
        ids = set()
        for e in self._entries:
            if e.entry_id in ids or e.previous_hash != prev:
                raise RemainderError('history has duplicate IDs or broken links')
            ids.add(e.entry_id)
            raw = asdict(e)
            given = raw.pop('entry_hash')
            if hashlib.sha256(canonical(raw)).hexdigest() != given:
                raise RemainderError('entry content does not match its record hash')
            prev = given
        return True

    def export(self):
        self.verify()
        return {'format': self.FORMAT, 'entries': self.entries(),
                'head': self._entries[-1].entry_hash if self._entries else ''}

    @classmethod
    def load(cls, payload):
        if payload.get('format') != cls.FORMAT:
            raise RemainderError('unknown format')
        entries = []
        for record in payload.get('entries', []):
            records = dict(record)
            records['source_ids'] = tuple(records['source_ids'])
            entries.append(RemainderEntry(**records))
        result = cls(entries)
        if result.export()['head'] != payload.get('head'):
            raise RemainderError('export head does not match history')
        return result

    def save(self, path):
        """Atomic snapshot to disk. Not an external append-only storage guarantee."""
        target = Path(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        content = canonical(self.export()) + b'\n'
        fd, temp = tempfile.mkstemp(prefix='.remainder-', dir=str(target.parent))
        try:
            with os.fdopen(fd, 'wb') as f:
                f.write(content)
                f.flush()
                os.fsync(f.fileno())
            os.replace(temp, target)
        finally:
            if os.path.exists(temp):
                os.unlink(temp)

    @classmethod
    def read(cls, path):
        return cls.load(json.loads(Path(path).read_text(encoding='utf-8')))
