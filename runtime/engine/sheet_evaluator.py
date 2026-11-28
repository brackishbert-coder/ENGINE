"""Finite, executable Sheet Engine function evaluator.

A reader R is a partition induced by a value map, not a claim of meaning.
F is deterministic and total over the supplied finite X.
This module implements the one-step classification and long-term darkness
in the source Sheet Engine's Function Evaluator formulation.
"""
from dataclasses import dataclass, asdict
from collections import defaultdict
from itertools import combinations
from math import log2

@dataclass(frozen=True)
class PairResult:
    x: str
    y: str
    before_seen: bool
    after_seen: bool
    merged: bool
    category: str
    dark: bool
    darkness_witness: tuple | None

class FiniteSheet:
    def __init__(self, states, transition, readers, prior=None):
        self.states = tuple(states)
        if not self.states or len(set(self.states)) != len(self.states):
            raise ValueError('states must be a nonempty unique finite sequence')
        self.transition = dict(transition)
        if set(self.transition) != set(self.states) or any(v not in self.states for v in self.transition.values()):
            raise ValueError('F must be total and map X to X')
        self.readers = {name:dict(values) for name, values in readers.items()}
        if not self.readers or any(set(r) != set(self.states) for r in self.readers.values()):
            raise ValueError('each reader must assign one value to every state')
        if prior is None:
            self.prior = {s:1/len(self.states) for s in self.states}
        else:
            self.prior = dict(prior)
            if set(self.prior) != set(self.states) or any(p < 0 for p in self.prior.values()) or abs(sum(self.prior.values())-1)>1e-9:
                raise ValueError('prior must be a probability distribution on X')
    def F(self, x, times=1):
        if times < 0:
            raise ValueError('times must be nonnegative')
        for _ in range(times): x=self.transition[x]
        return x
    def darkness(self, reader, x, y):
        """Exact finite-state proof of all-t>=0 observational equivalence.
        Returns (dark, witness). Witness is first distinguishing time if not dark,
        or (cycle_start, cycle_length) proving permanent equivalence if dark.
        """
        R=self.readers[reader]
        visited={}
        pair=(x,y)
        t=0
        while pair not in visited:
            if R[pair[0]] != R[pair[1]]:
                return False, ('distinguishing_time',t)
            visited[pair]=t
            pair=(self.F(pair[0]),self.F(pair[1]))
            t+=1
        return True, ('cycle_start_length', visited[pair], t-visited[pair])
    def evaluate_pair(self, reader, x, y):
        R=self.readers[reader]
        fx,fy=self.F(x),self.F(y)
        before=R[x]!=R[y]
        after=R[fx]!=R[fy]
        merged=fx==fy
        if before:
            if after:
                cat='preserved'
            elif merged:
                cat='destroyed'
            else:
                cat='hidden'
        else:
            cat='revealed' if after else 'still_unseen'
        dark,witness=self.darkness(reader,x,y)
        return PairResult(x,y,before,after,merged,cat,dark,witness)
    def evaluate(self, reader):
        return [self.evaluate_pair(reader,x,y) for x,y in combinations(self.states,2)]
    def partition(self, reader, after=False):
        r=self.readers[reader]
        blocks=defaultdict(list)
        for s in self.states:
            blocks[r[self.F(s)] if after else r[s]].append(s)
        return tuple(tuple(block) for block in blocks.values())
    def uncertainty(self, reader, after=False):
        """H(X|R(F(X))) for fixed prior p(X), in bits."""
        r=self.readers[reader]
        probs=defaultdict(float)
        for s in self.states:
            probs[r[self.F(s)] if after else r[s]]+=self.prior[s]
        def H(vals):return -sum(p*log2(p) for p in vals if p)
        return H(self.prior.values())-H(probs.values())
    def report(self):
        return {
            'states':self.states,
            'transition':self.transition,
            'readers':{
                name:{
                    'pairs':[asdict(x) for x in self.evaluate(name)],
                    'before_partition':self.partition(name),
                    'after_partition':self.partition(name,True),
                    'uncertainty_before_bits':self.uncertainty(name),
                    'uncertainty_after_bits':self.uncertainty(name,True),
                    'delta_bits':self.uncertainty(name,True)-self.uncertainty(name),
                }
                for name in self.readers
            },
            'interpretation_note':'Categories depend on each declared reader. Merges are reader-independent; dark is a separate long-term property.'
        }

def source_example():
    return FiniteSheet(
        ('a','b','c','d'),
        {'a':'c','b':'d','c':'d','d':'d'},
        {'R1':{'a':0,'b':0,'c':1,'d':1},
         'R2':{'a':0,'b':1,'c':0,'d':1}}
    )
