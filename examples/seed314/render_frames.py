from pathlib import Path
import os,sys,bisect,time,json
P=Path(__file__).resolve().parent;OUT=P/'frames';OUT.mkdir(exist_ok=True)
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'engine_mp4'))
sys.path.insert(0,str(P))
from director_input import build_director,EVENTS,NAMES
for k in range(31):
    os.environ['PAWNE_SEGMENT']=str(k)
    d=build_director()
    # Keep positions continuous across 48-second chunks
    prev=EVENTS[:40*k]
    last={a:(100+i*112,120+25*(i%2)) for i,a in enumerate(NAMES)}
    for ev in prev:last[ev['from']]=tuple(ev['target'])
    # apply offsets correction to all snapshot states of this chunk
    diff={a:(last[a][0]-(100+i*112),last[a][1]-(120+25*(i%2))) for i,a in enumerate(NAMES)}
    ends=[];t=0
    for spec,dur in d.specs:t+=dur;ends.append(t)
    for j in range(40):
        ms=int((j+.5)*1200)
        n=bisect.bisect_right(ends,ms)
        if n>=len(d.specs):n=len(d.specs)-1
        spec=json.loads(json.dumps(d.specs[n][0]))
        image=d.render(spec,check=False)
        path=OUT/f'f{k*40+j:04d}.jpg'
        image.save(path,quality=83,optimize=True)
    print('frames',k*40+40,flush=True)
