import os,json,math
from pathlib import Path
from doodle_director_original import Director,Stroke,INK,ORANGE,PURPLE,CYAN,YELLOW,DIM,GHOST
P=Path(__file__).parent
EVENTS=json.loads((P/'events.json').read_text())['events']
ART=json.loads((P/'art_strokes.json').read_text())
NAMES=['#io+','#io-','#ONE','#ZRO','#TRASH']
COLORS=[CYAN,PURPLE,ORANGE,YELLOW,INK]

def shape(i):
    col=COLORS[i]
    if i<3 and ART[i]:
        # These are vector contours traced from user's three artworks, not pasted photos.
        out=[]
        for j,pts in enumerate(ART[i]):
            out.append(Stroke('art%d_%d'%(i,j),[(px*.83,py*.83) for px,py in pts],col,1.6,314))
        return out
    # The two remaining employees keep their distinct geometric appearances
    if i==3:
        return [Stroke('square',[(0,0),(56,0),(56,56),(0,56),(0,0)],col,3,314),Stroke('cross',[(13,20),(43,20)],col,2,314)]
    return [Stroke('body',[(15,2),(40,2),(59,20),(48,53),(10,53),(0,25),(15,2)],col,3,314),Stroke('eyes',[(16,18),(22,18),(30,18),(36,18)],col,2,314)]

def build_director():
    k=int(os.environ.get('PAWNE_SEGMENT','0')); subset=EVENTS[k*40:(k+1)*40]
    d=Director('Pawn E / Seed 314', seed=314,ms=300)
    # map is native Director ink; only the actors are sticky
    roads=[]
    for y in [150,275,400]:roads.append(Stroke('street',[(30,y),(690,y)],DIM,2,314))
    for x in [100,325,550]:roads.append(Stroke('road',[(x,102),(x,430)],DIM,2,314))
    for ix in range(3):
        for iy in range(3):
            x=125+ix*225;y=170+iy*112
            roads.append(Stroke('site',[(x-22,y-12),(x+22,y-12),(x+22,y+12),(x-22,y+12),(x-22,y-12)],GHOST,1,314))
    d.group('town',roads)
    d.state['reveal']['town']=d.total('town')
    for i,a in enumerate(NAMES):
        d.group('a%d'%i,shape(i),layer='sticky')
        d.state['reveal']['a%d'%i]=d.total('a%d'%i)
        # reconstruct approximate prior locations deterministically without replaying footage
        d.state['offset']['a%d'%i]=(100+i*112,120+25*(i%2))
    if k==0:
        # source question Q0 is intentionally empty, and engine must not forge the content
        d.card(['PAWN E / 314','QUESTION QUEUES', 'Q0: OPEN'],1200)
        # still total 48s below: first move will have 0 caption and shorter hold
    for j,e in enumerate(subset):
        actor=NAMES.index(e['from']); name='a%d'%actor
        ox,oy=d.state['offset'][name]
        tx,ty=e['target']
        # actors positioned as original ink contours centered from offset
        dx=(tx-ox);dy=(ty-oy)
        caption=e['from']+' '+e['operation']+' '+e['to']+': '+e['utterance']
        if len(caption)>66:caption=caption[:63]+'...'
        d.move(name,dx,dy,frames=4,ms=300,caption=caption)
        if k==0 and j==0:
            # account for 1.2s title
            d.specs=d.specs[4:] if False else d.specs
    # total exactly 48s; first segment title must fit without stretching timeline
    if k==0:
        # drop first four 300ms movement specs (keep the title and 39 remaining movements)
        d.specs=d.specs[:1]+d.specs[5:]
    if k==30:
        # replace last 11sec with credits in this segment
        ms_total=sum(ms for _,ms in d.specs)
        # retain about 37sec and then credits = 11sec
        acc=0;keep=[]
        for spec,ms in d.specs:
            if acc+ms>37000:break
            keep.append((spec,ms));acc+=ms
        if acc<37000:
            state,duration=keep[-1];keep[-1]=(state,duration+(37000-acc))
        d.specs=keep
        d.card(['PAWN E / SEED 314','Doodle Director', 'Guardian: Commander Carrot','High-level, out-of-system work'],11000)
    if os.environ.get('PAWNE_TEST')=='1':
        d.specs=d.specs[:5]
    else:
        assert sum(ms for _,ms in d.specs)==48000,(k,sum(ms for _,ms in d.specs))
    return d
