"""Review-only witness ledger for the *actual* Pawn-E story learning loop.
Does not invent dialogue, amend knowledge, or resolve participant offers.
"""
from __future__ import annotations
import hashlib, json
from sheet_integration.host import SheetLivePawnE

class LearningWitnessHost(SheetLivePawnE):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.rule_exchanges=[]

    def record_rule_exchange(self, *, conversation_index, when, teller, listener, rule,
                             before, after, reported_learned, told_text):
        if not (isinstance(conversation_index,int) and conversation_index>=0):
            raise ValueError('invalid meeting index')
        if teller not in range(5) or listener not in range(5) or teller==listener:
            raise ValueError('invalid characters')
        before=set(before); after=set(after)
        delta=after-before
        if before-after:raise ValueError('knowledge loss during tell')
        if delta != ({rule} if reported_learned else set()):
            raise ValueError('learning claim does not match actual knowledge change')
        if rule in before and reported_learned:
            raise ValueError('duplicate rule falsely reported as newly learned')
        snapshot={'conversation_index':conversation_index, 'time':float(when),
                  'teller':teller,'listener':listener,'rule':str(rule),
                  'before':sorted(before),'after':sorted(after),
                  'reported_learned':bool(reported_learned), 'learned_delta':sorted(delta),
                  'told_text_sha256':hashlib.sha256(str(told_text).encode('utf-8')).hexdigest()}
        self.rule_exchanges.append(snapshot)
        return snapshot

    def export(self):
        data=super().export()
        by_meeting={}
        for rec in self.rule_exchanges:
            by_meeting.setdefault(rec['conversation_index'],[]).append(rec)
        data['grammar_learning']={'format':'pawne.grammar-learning-witness.v1',
             'source':'sim2.py make_convo actual rule tell/learn loop',
             'events':self.rule_exchanges,
             'meeting_counts':{str(k):len(v) for k,v in sorted(by_meeting.items())},
             'modifies_knowledge':False,'adds_synthetic_dialogue':False}
        return data
