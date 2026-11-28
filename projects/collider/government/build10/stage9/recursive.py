"""Content-addressed recursive interpretation with explicit inward offers."""
import hashlib,json
import numpy as np
from stage5.feedback import FeedbackHost

def digest(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,allow_nan=False).encode()).hexdigest()

class Graph:
    def __init__(self): self.nodes={}; self.offers=[]
    def add(self, points, parent=None, origin=None):
        p=np.asarray(points,float)
        if p.ndim!=2 or not p.size or not np.isfinite(p).all(): raise ValueError('finite matrix required')
        if parent is not None and parent not in self.nodes: raise ValueError('unknown parent')
        node={'parent':parent,'origin':origin,'points':p.tolist(),'dimension':p.shape[1]}
        key=digest(node); self.nodes[key]=node; return key
    def interpret(self,key):
        p=np.asarray(self.nodes[key]['points']); n=p.shape[1]
        # Independent nonlinear coordinate, retained rather than projected away.
        q=np.column_stack((p,np.sum(p*p,axis=1)))
        # Reversible shear couples the new coordinate back into existing coordinates.
        q[:,0]+=q[:,-1]*.25
        return self.add(q,key,{'operator':'quadratic lift and shear','input_dimension':n})
    def recover(self,key):
        node=self.nodes[key]; p=np.asarray(node['points']); p[:,0]-=.25*p[:,-1]; return p[:,:-1]
    def offer(self,key,packet_index):
        p=np.asarray(self.nodes[key]['points']); d=np.linalg.norm(p-p[packet_index],axis=1)
        order=np.argsort(d); unique=len(order)==1 or d[order[1]]>1e-8
        offer={'node':key,'candidate_index':int(order[0]) if unique else None,'margin':float(d[order[1]]) if len(order)>1 else None,'status':'unresolved'}
        self.offers.append(offer); return offer
    def export(self): return {'nodes':self.nodes,'offers':self.offers}

class RecursiveHost(FeedbackHost):
    def __init__(self,*args,**kwargs): super().__init__(*args,**kwargs); self.graph=Graph()
    def transmit(self,teller,listener,rule,knowledge,vocabulary,time):
        delivered=super().transmit(teller,listener,rule,knowledge,vocabulary,time)
        event=self.onion.events[-1]; book=event['layers'][-1]['points']; vocab=sorted(vocabulary)
        root=self.graph.add(book,origin={'onion_hash':event['layers'][-1]['hash'],'time':time,'teller':teller,'listener':listener})
        key=root
        for _ in range(3): key=self.graph.interpret(key)
        offer=self.graph.offer(key,vocab.index(rule)); offer['rule']=vocab[offer['candidate_index']] if offer['candidate_index'] is not None else None
        # Advisory only: original delivery gate and explicit participation remain authoritative.
        return delivered
    def export(self):
        out=super().export(); out['recursive']=self.graph.export(); return out
