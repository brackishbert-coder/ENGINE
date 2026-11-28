"""Axiom 18: explicit nonconsumptive extensions; no automatic interpreter or referee.

The parent remainder is append-only. Each operation records an actor's choice.
The system does not determine whether an interpretation holds universally.
"""
from __future__ import annotations
from dataclasses import dataclass
from pathlib import Path
from typing import Any
import hashlib
import json
from remainder import RemainderContainer, RemainderError
from remainder.container import canonical

class ExtensionError(ValueError):
    pass

def snapshot(value: Any):
    try:
        return json.loads(canonical(value))
    except (TypeError, ValueError) as exc:
        raise ExtensionError('content must be JSON-serializable') from exc

def fingerprint(value: Any) -> str:
    return hashlib.sha256(canonical(value)).hexdigest()

@dataclass(frozen=True)
class WorkingCopy:
    copy_id: str
    parent_entry_id: str
    parent_hash: str
    owner: str
    content: Any
    content_hash: str
    predecessor_id: str | None = None

class ExtensionWorkspace:
    """Mutable only in the sense that participants add new immutable copies.

    A workspace never receives ownership of or mutates the original container.
    Copies can be made from a remainder entry or another copy. New versions are
    distinct records. Nothing processes a copy unless a participant calls an API.
    """
    def __init__(self, original: RemainderContainer):
        self.original = original
        self._copies: dict[str, WorkingCopy] = {}

    def _parent(self, entry_id: str) -> dict:
        matches = [e for e in self.original.entries() if e['entry_id'] == entry_id]
        if not matches:
            raise ExtensionError('source remainder entry does not exist')
        return matches[0]

    def copy(self, *, entry_id: str, copy_id: str, participant: str) -> WorkingCopy:
        if not copy_id or not participant or copy_id in self._copies:
            raise ExtensionError('unique copy ID and participant are required')
        e = self._parent(entry_id)
        content = snapshot(e['content'])
        record = WorkingCopy(copy_id, entry_id, e['entry_hash'], participant,
                             content, fingerprint(content))
        self._copies[copy_id] = record
        return record

    def remix(self, *, from_copy_id: str, new_copy_id: str, participant: str,
              content: Any) -> WorkingCopy:
        if from_copy_id not in self._copies:
            raise ExtensionError('parent working copy does not exist')
        if not new_copy_id or not participant or new_copy_id in self._copies:
            raise ExtensionError('unique new copy ID and participant are required')
        parent = self._copies[from_copy_id]
        value = snapshot(content)
        record = WorkingCopy(new_copy_id, parent.parent_entry_id, parent.parent_hash,
                             participant, value, fingerprint(value), from_copy_id)
        self._copies[new_copy_id] = record
        return record

    def copies(self):
        # Detached snapshots; callers cannot edit internal values.
        return tuple(snapshot(c.__dict__) for c in self._copies.values())

    def export_copies(self) -> dict:
        """Portable snapshot of working copies, independent from the room history."""
        copies = list(self.copies())
        return {'format': 'pawne.extension.workspace.v1', 'copies': copies,
                'snapshot_hash': fingerprint(copies)}

    def save_copies(self, path):
        target = Path(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        payload = self.export_copies()
        # Workspace snapshots do not provide immutable-storage guarantees.
        from tempfile import NamedTemporaryFile
        import os
        with NamedTemporaryFile('wb', dir=target.parent, prefix='.workspace-',
                                delete=False) as f:
            tmp = f.name
            f.write(canonical(payload) + b'\n')
            f.flush()
            os.fsync(f.fileno())
        try:
            os.replace(tmp, target)
        finally:
            if os.path.exists(tmp):
                os.unlink(tmp)

    @classmethod
    def read_copies(cls, original: RemainderContainer, path):
        payload = json.loads(Path(path).read_text(encoding='utf-8'))
        if payload.get('format') != 'pawne.extension.workspace.v1':
            raise ExtensionError('unknown workspace snapshot format')
        copies = payload.get('copies', [])
        if fingerprint(copies) != payload.get('snapshot_hash'):
            raise ExtensionError('working copy snapshot checksum mismatch')
        result = cls(original)
        for value in copies:
            c = WorkingCopy(**value)
            if c.copy_id in result._copies or not c.copy_id or not c.owner:
                raise ExtensionError('invalid or duplicate working copy ID')
            parent = result._parent(c.parent_entry_id)
            if parent['entry_hash'] != c.parent_hash or fingerprint(c.content) != c.content_hash:
                raise ExtensionError('copy does not match original or content hash')
            if c.predecessor_id and c.predecessor_id not in result._copies:
                raise ExtensionError('missing predecessor working copy')
            if c.predecessor_id:
                earlier = result._copies[c.predecessor_id]
                if (c.parent_entry_id, c.parent_hash) != (earlier.parent_entry_id, earlier.parent_hash):
                    raise ExtensionError('working copy provenance mismatch')
            result._copies[c.copy_id] = c
        return result

    def submit(self, *, copy_id: str, submission_id: str, participant: str,
               claim: str, declared_conditions: Any) -> dict:
        """Append a proposal to the SAME remainder container, not to its source entry.

        A claim is unproven until someone attaches evidence and a scoped finding.
        No rule automatically promotes it or marks it accepted.
        """
        if copy_id not in self._copies or not submission_id or not participant or not claim.strip():
            raise ExtensionError('copy, unique submission, participant and claim required')
        c = self._copies[copy_id]
        # Source content remains unchanged; provenance verified before submission.
        origin = self._parent(c.parent_entry_id)
        if origin['entry_hash'] != c.parent_hash:
            raise ExtensionError('original entry hash changed')
        conditions = snapshot(declared_conditions)
        record = self.original.leave(
            entry_id=submission_id, author=participant, kind='proposed-extension',
            content={'original_entry_id': c.parent_entry_id,
                     'original_entry_hash': c.parent_hash,
                     'working_copy_id': copy_id,
                     'working_copy_predecessor': c.predecessor_id,
                     'working_copy_owner': c.owner,
                     'candidate': snapshot(c.content), 'candidate_hash': c.content_hash,
                     'claim': claim, 'declared_conditions': conditions,
                     'status': 'unresolved'},
            source_ids=(c.parent_entry_id, copy_id))
        return snapshot(record.__dict__)

    def record_test(self, *, submission_id: str, test_id: str, tester: str,
                    finding: str, method: str, evidence: Any) -> dict:
        """Record an explicitly supplied test finding; never silently judge.

        Findings are scoped reports, NOT authoritative status replacements:
        competing findings may coexist, and all are append-only.
        """
        if finding not in ('holds', 'fails', 'unresolved'):
            raise ExtensionError('test finding must be holds, fails, or unresolved')
        if not tester or not method.strip() or not test_id:
            raise ExtensionError('test ID, tester and method are required')
        entry = self._parent(submission_id)
        if entry['kind'] != 'proposed-extension':
            raise ExtensionError('tests must refer to an extension proposal')
        ev = snapshot(evidence)
        record = self.original.leave(
            entry_id=test_id, author=tester, kind='extension-test',
            content={'submission_id': submission_id,
                     'submission_hash': entry['entry_hash'],
                     'finding': finding, 'method': method,
                     'evidence': ev, 'evidence_hash': fingerprint(ev)},
            source_ids=(submission_id,))
        return snapshot(record.__dict__)

    def history(self, submission_id: str) -> dict:
        submission = self._parent(submission_id)
        if submission['kind'] != 'proposed-extension':
            raise ExtensionError('not an extension submission')
        tests = [e for e in self.original.entries() if e['kind'] == 'extension-test'
                 and e['content']['submission_id'] == submission_id]
        return {'submission': submission, 'tests': tests,
                'overall_status': 'not_auto_adjudicated'}
