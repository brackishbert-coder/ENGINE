"""Experimental geometric grammar channel; original learning gate remains authoritative."""
import numpy as np
from stage4.agency import AgencyHost

class FeedbackHost(AgencyHost):
    def __init__(self, dimensions, *, obstruct=False, **kwargs):
        super().__init__(dimensions, **kwargs)
        self.feedback=[]; self.obstruct=obstruct
    def transmit(self, teller, listener, rule, knowledge, vocabulary, time):
        if rule not in knowledge[teller]: raise ValueError('unowned rule')
        vocab=sorted(vocabulary); n=self.onion.dimensions[-1]
        # Distinct unit-circle codewords, lifted through the onion.
        angles=np.arange(len(vocab))*2*np.pi/len(vocab)
        code=np.column_stack((np.cos(angles),np.sin(angles)))
        event=self.onion.translate(code, {'kind':'grammar_channel','teller':teller,'listener':listener,'time':time})
        book=np.asarray(event['layers'][-1]['points']); packet=book[vocab.index(rule)].copy()
        if self.obstruct: packet[:]=0
        distances=np.linalg.norm(book-packet,axis=1); order=np.argsort(distances)
        decoded=vocab[order[0]] if distances[order[0]]<1e-8 and (len(order)==1 or distances[order[1]]>1e-8) else None
        accepted=decoded==rule
        self.feedback.append({'time':time,'teller':teller,'listener':listener,'rule':rule,'dimension':n,'packet':packet.tolist(),'decoded':decoded,'delivered':accepted,'learned':None})
        return accepted
    def outcome(self, learned):
        self.feedback[-1]['learned']=bool(learned)
    def export(self):
        out=super().export(); out['grammar_feedback']=self.feedback; return out
