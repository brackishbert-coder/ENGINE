
import os,sys,math,subprocess,struct,time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'engine_mp4'))
from doodle_director_original import Director,Stroke,INK,ORANGE,PURPLE,WARM
from director_bridge import render_director_mp4
import numpy as np
# Numerical acceleration for our own codecs: no third-party media encoder.
import h264_encoder as hc, aac_encoder as ac
def fast_yuv(rgb,w,h):
    if w%2 or h%2 or w%16 or h%16:
        return original_yuv(rgb,w,h)
    a=np.frombuffer(rgb,dtype=np.uint8).reshape(h,w,3).astype(np.int32)
    r,g,b=a[:,:,0],a[:,:,1],a[:,:,2]
    y=np.clip(((66*r+129*g+25*b+128)>>8)+16,0,255).astype('uint8')
    avg=(a.reshape(h//2,2,w//2,2,3).sum(axis=(1,3))+2)//4
    r,g,b=avg[:,:,0],avg[:,:,1],avg[:,:,2]
    cb=np.clip(((-38*r-74*g+112*b+128)>>8)+128,0,255).astype('uint8')
    cr=np.clip(((112*r-94*g-18*b+128)>>8)+128,0,255).astype('uint8')
    return y.tobytes(),cb.tobytes(),cr.tobytes(),w,h
original_yuv=hc.rgb_to_yuv420
hc.rgb_to_yuv420=fast_yuv
cache={}
def fast_mdct(samples,n):
    if n not in cache:
        ix=np.arange(2048)
        cache[n]=(np.sin(np.pi/2048*(ix+.5)),
            np.cos(np.pi/1024*(ix[:,None]+512.5)*(np.arange(n)[None,:]+.5)))
    win,tab=cache[n]
    return ((np.asarray(samples,dtype=np.float64)*win)@tab).tolist()
ac._mdct_sparse=fast_mdct
SRC=str(Path(__file__).resolve().parent/'inputs'/'Wuuuuuuub 2(2).m4a')
OUT=str(Path(__file__).resolve().parent/'out'/'PawnE_Three_Travelers_First_Production.mp4')
GOLD=(255,207,52); TEAL=(40,225,202); BLUE=(67,166,255); PINK=(255,102,180); LIME=(123,240,83)
def path(name,pts,color,width=3,seed=27):return Stroke(name,pts,color,width,seed,wobble=.35)
def ring(name,x,y,r,color,width=3):
 return path(name,[(x+r*math.cos(2*math.pi*i/40),y+r*math.sin(2*math.pi*i/40)) for i in range(41)],color,width)
def zig(name,x,y,color):
 return path(name,[(x+i*13,y+17*math.sin(i*math.pi/2)) for i in range(8)],color,3)
d=Director('PAWN-E // THE NIGHT SHIFT',seed=20261121,ms=140)
# Underlying roads and environments are newly drawn; no photo goes on screen.
bg=[path('roadA',[(35,380),(100,325),(175,350),(250,270),(350,255),(440,175),(540,170),(665,95)],(53,133,130),5),
    path('roadB',[(45,115),(130,155),(190,128),(305,190),(410,155),(530,232),(640,300)],(70,92,126),4)]
for j,(x,y,r,c) in enumerate([(140,130,52,TEAL),(285,290,35,GOLD),(400,130,56,PINK),(550,335,50,LIME),(625,105,27,BLUE)]):
 bg.append(ring(f'island{j}',x,y,r,c,3))
d.group('world',bg)
d.draw('world',frames=9,ms=140,caption='Three travelers. One very unusual invitation.')
# Fish in bowl riding blue striped quadruped - reinterpretation, not copied photograph
fish=[ring('bowl',115,160,49,BLUE,3),path('water',[(77,174),(95,168),(115,174),(135,170),(158,174)],BLUE,3),
      ring('fishHead',114,151,13,GOLD,4),path('fishTail',[(128,151),(149,139),(149,161),(128,151)],GOLD,4),
      path('mount',[(65,210),(84,195),(162,200),(183,181),(191,190),(185,205),(167,216),(70,218),(65,210)],TEAL,4),
      path('legs',[(86,218),(79,246),(111,228),(113,246),(155,217),(169,246)],TEAL,4),
      path('stripes',[(98,199),(105,216),(118,198),(125,216),(141,201),(148,216)],INK,3),
      path('face',[(185,184),(190,181),(197,186)],PINK,4)]
deer=[path('deer',[(275,188),(290,169),(340,172),(363,145),(382,151),(371,171),(349,185),(350,213),(332,233),(329,190),(309,217),(302,193),(276,203),(275,188)],TEAL,4),
      path('antlers',[(369,145),(356,125),(348,112),(356,125),(363,112),(373,132),(386,114)],LIME,3),
      path('fountain',[(308,181),(307,207),(312,222),(306,241)],BLUE,3),
      ring('deereye',369,151,3,PINK,2)]
turtle=[ring('shell',525,192,44,LIME,4),ring('spiral',525,192,21,GOLD,3),
        path('feet',[(489,220),(473,241),(496,229),(553,225),(567,239),(552,211)],LIME,4),
        path('neck',[(559,180),(581,151),(591,159),(587,184),(564,197)],LIME,5),
        ring('eye',584,156,4,PINK,2),
        path('fireworks',[(517,140),(523,109),(522,140),(502,116),(522,140),(542,115),(522,140)],PINK,3)]
d.group('fishTraveler',fish,layer='sticky')
d.group('deerTraveler',deer,layer='sticky')
d.group('turtleTraveler',turtle,layer='sticky')
d.draw('fishTraveler',frames=2,ms=140,caption='A fish and its traveling bowl set out.')
d.move('fishTraveler',185,50,frames=36,ms=140,caption='A sky-road bends around an impossible pond.')
d.hold(2500)
d.draw('deerTraveler',frames=2,ms=140,caption='A deer carries a rainstorm where a backpack belongs.')
d.move('deerTraveler',-85,94,frames=42,ms=140,caption='Every puddle is a different doorway.')
d.hold(2500)
d.draw('turtleTraveler',frames=2,ms=140,caption='A turtle arrives with its own fireworks.')
d.move('turtleTraveler',-140,-102,frames=43,ms=140,caption='The shortest road turns out to be a dance floor.')
d.hold(2500)
# Party staging, built by Doodle Director, not imported artwork
party=[]
for i in range(12):
 x=72+(i%6)*114;y=90+(i//6)*295
 party.append(ring('bulb'+str(i),x,y,7,[GOLD,PINK,BLUE,LIME][i%4],3))
for i in range(6):
 x=150+65*i
 party.append(zig('confetti'+str(i),x,65+(i%2)*30,[PINK,GOLD,LIME,BLUE][i%4]))
party.extend([ring('dancefloor',360,276,100,PURPLE,4),
              ring('dancefloorinner',360,276,77,BLUE,3)])
d.group('party',party)
d.draw('party',frames=2,ms=140,caption='Pond. Pond. Pond. Pawn-E.')
d.move_together(['fishTraveler','deerTraveler','turtleTraveler'],15,-25,frames=80,ms=140,caption='Nobody explains the party. Everybody dances.')
d.move_together(['fishTraveler','deerTraveler','turtleTraveler'],-18,20,frames=80,ms=140,caption='The party keeps the question open.')
d.hold(3500,caption='PAWN-E   /   KEEP THE PARTY MOVING')
# Fill exactly 60 seconds, excluding no extra credits, with a final stable view
elapsed=sum(ms for _,ms in d.specs)
if elapsed<60000:d.hold(60000-elapsed,caption='A night in the doodleverse.')
else:
 # proportional scaling to exactly sixty seconds, rounded to nearest 10ms.
 scale=60000/elapsed
 dur=[max(10,round(ms*scale/10)*10) for _,ms in d.specs]
 dur[-1]+=60000-sum(dur)
 d.specs=[(sp,ms) for (sp,_),ms in zip(d.specs,dur)]
print('Director',len(d.specs),'specs',sum(ms for _,ms in d.specs)/1000,'sec',flush=True)
# Decode supplied M4A *input* to PCM. Our original engine encodes H.264, AAC and MP4.
# This external input decoder is disclosed in production README.
rate=48000; seconds=60
proc=subprocess.run(['ffmpeg','-v','error','-i',SRC,'-t',str(seconds),'-ac','1','-ar',str(rate),'-f','f32le','-'],stdout=subprocess.PIPE,check=True)
pcm=np.frombuffer(proc.stdout,dtype='<f4')
n=seconds*rate
if len(pcm)<n: pcm=np.pad(pcm,(0,n-len(pcm)))
# mono: reduce original AAC's own sparse-band distortion
pcm=(pcm[:n]*0.32).astype('float32').tolist()
print('Audio PCM ready',len(pcm),flush=True)
start=time.monotonic()
output=render_director_mp4(d,OUT,width=480,height=320,fps=8,pcm=[pcm],channels=1,max_sfb=8)
print('WROTE',output,'BYTES',os.stat(output).st_size,'ELAPSED',time.monotonic()-start,flush=True)
