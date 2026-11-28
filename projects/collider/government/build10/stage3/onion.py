"""Explicit, reversible coordinate translations; no automatic participation."""
import numpy as np
import hashlib,json
from integration.host import LivePawnE

def digest(x): return hashlib.sha256(json.dumps(x,sort_keys=True).encode()).hexdigest()
class Onion:
    def __init__(self, dimensions):
        self.dimensions=tuple(dimensions)
        if not self.dimensions or any(type(n) is not int or n<2 for n in self.dimensions) or any(a>=b for a,b in zip((2,)+self.dimensions,self.dimensions)):
            raise ValueError('strictly increasing dimensions above 2 required')
        self.events=[]
    def translate(self, points, origin):
        p=np.asarray(points,dtype=float)
        if p.ndim!=2 or p.shape[1]!=2 or not np.isfinite(p).all(): raise ValueError('finite 2D points required')
        layers=[]; parent=digest({'origin':origin,'points':p.tolist()})
        for n in self.dimensions:
            old=p.shape[1]; p=np.pad(p,((0,0),(0,n-old)))
            # Orthogonal plane rotations couple old and newly introduced coordinates.
            rotations=[]
            for j in range(old,n):
                i=(j-old)%old; angle=(j+1)*0.37; c,s=np.cos(angle),np.sin(angle)
                a,b=p[:,i].copy(),p[:,j].copy(); p[:,i]=c*a-s*b; p[:,j]=s*a+c*b
                rotations.append([i,j,angle])
            layer={'parent':parent,'dimension':n,'input_dimension':old,'rotations':rotations,'points':p.tolist()}
            parent=digest(layer); layer['hash']=parent; layers.append(layer)
        event={'origin':origin,'source':np.asarray(points).tolist(),'layers':layers}; self.events.append(event); return event
    @staticmethod
    def recover(event):
        p=np.asarray(event['layers'][-1]['points'],float)
        for layer in reversed(event['layers']):
            for i,j,angle in reversed(layer['rotations']):
                c,s=np.cos(angle),np.sin(angle); a,b=p[:,i].copy(),p[:,j].copy(); p[:,i]=c*a+s*b; p[:,j]=-s*a+c*b
            p=p[:,:layer['input_dimension']]
        return p
class OnionHost(LivePawnE):
    def __init__(self,dimensions,**kwargs):
        super().__init__(**kwargs); self.onion=Onion(dimensions)
    def encounter(self,**kwargs):
        record=super().encounter(**kwargs)
        self.onion.translate([record['midpoint']],{'kind':'meeting','offer_id':record['offer_id'],'agents':record['characters'],'decision':record['decision']})
        return record
    def export(self):
        out=super().export(); out['onion']=self.onion.events; return out
