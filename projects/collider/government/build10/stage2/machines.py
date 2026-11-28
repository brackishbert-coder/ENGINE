"""Bounded execution of original geometry kernels, not full 96969 machines."""
import ast,json,hashlib,types,math
from pathlib import Path
import numpy as np
from scipy import ndimage as ndi
from skimage import measure
from PIL import Image,ImageDraw
ROOT=Path(__file__).resolve().parents[1]/'original_machines'
def load_functions(path,names,env):
    tree=ast.parse(path.read_text()); nodes=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name in names]
    if {n.name for n in nodes}!=set(names): raise ValueError('missing original kernel')
    exec(compile(ast.Module(body=nodes,type_ignores=[]),str(path),'exec'),env)
    return env

def serial(st):
    return [dict(name=s['name'],pts=s['pts'].tolist(),col=list(s['col']),w=s['w']) for s in st]

def fingerprint(st): return hashlib.sha256(json.dumps(serial(st),sort_keys=True).encode()).hexdigest()
class Kernels:
    def __init__(self):
        self.events=[]; self.states={}; self.envs={}
        for identity,folder,file,names in [('object','the_object_machine','object_first.py',['clip_to_box','isolate','consume','ring','turn']),('path','the_path_machine','route_first.py',['box_sheet','in_box','clip_sheet','part','things','apply','prepare'])]:
            p=ROOT/folder
            # Original sheet constants; palette values only needed by ring/spiral, not used in this build.
            env=dict(np=np,ndi=ndi,measure=measure,Image=Image,ImageDraw=ImageDraw,G=176,HALF=1.4,CELL=2.8/176,PEN=1.2)
            load_functions(p/'sheet.py',['to_grid','to_sheet','field'],env)
            self.envs[identity]=load_functions(p/file,names,dict(np=np,ndi=ndi,math=math,S=types.SimpleNamespace(**env)))
            self.states[identity]=[dict(name=s['name'],pts=np.asarray(s['pts'],float),col=tuple(s['col']),w=float(s['w'])) for s in json.loads((p/'pawnee_environment.json').read_text())['features']]
    def execute(self,identity,offer):
        before=self.states[identity]; e=self.envs[identity]
        if identity=='object':
            after=e['turn'](before); op='turn'; samples=[]
        else:
            # Explicit demonstration target: bounding box of source geometry, not a town location.
            pts=np.vstack([s['pts'] for s in before]); grid=e['S'].to_grid(pts); lo=grid.min(0); hi=grid.max(0)
            target={'box':[lo[1],lo[0],hi[1],hi[0]]}; base,extra=e['prepare']('turn',before,target)
            samples=[{'s':s,'hash':fingerprint(e['apply']('turn',base,target,s,extra))} for s in (0,.25,.5,.75,1)]
            after=e['apply']('turn',base,target,1,extra); op='turn'
        record=dict(identity=identity,offer_id=offer.id,time=offer.time,operation=op,before=fingerprint(before),after=fingerprint(after),samples=samples,geometry=serial(after),scope='environment sheet only; no town-coordinate mapping')
        self.states[identity]=after; self.events.append(record); return record
    def callbacks(self): return {k:lambda offer,k=k:self.execute(k,offer) for k in self.states}
