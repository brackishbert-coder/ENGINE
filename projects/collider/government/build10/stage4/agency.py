"""Optional agent-owned search policy; never resolves participation offers."""
import numpy as np
from stage3.onion import OnionHost

class AgencyHost(OnionHost):
    def __init__(self, dimensions, **kwargs):
        super().__init__(dimensions, **kwargs)
        self.agency=[]
    def seek(self, actor, agents, knowledge, time):
        # Independent knowledge coordinates, not zero padding of town geometry.
        rules=sorted(set().union(*knowledge)); n=self.onion.dimensions[-1]
        if n < 3: raise ValueError('need an independent coordinate')
        # Each layer is a different embedding of the same agent-owned state.
        # Rule coordinates are distributed over available extra axes.
        p=np.zeros((len(agents),n)); p[:,:2]=np.array([(a.x,a.y) for a in agents])/500
        for i,k in enumerate(knowledge):
            for j,r in enumerate(rules):
                if r in k: p[i,2+j%(n-2)]+=1
        i=actor.i; candidates=[]
        for a in agents:
            if a.i==i: continue
            # Peer knowledge coordinates are experimental omniscient observations,
            # explicitly used here as an oracle to test the opportunity interface.
            gain=len(knowledge[a.i]-knowledge[i]); distance=float(np.linalg.norm(p[a.i]-p[i]))
            candidates.append({'peer':a.i,'potential_rules':gain,'distance':distance,'score':gain/(1+distance)})
        chosen=max(candidates,key=lambda c:(c['score'],-c['peer']))['peer']
        self.agency.append({'time':time,'actor':i,'dimension':n,'coordinates':p.tolist(),'candidates':candidates,'chosen':chosen,'policy':'experimental knowledge oracle'})
        return agents[chosen]
    def export(self):
        out=super().export(); out['agency']=self.agency; return out
