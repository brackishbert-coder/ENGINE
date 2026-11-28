"""Pawn-E government internship video application. Original Director + owned codecs.
Outside ffmpeg is used ONLY to decode source MP3 (GOLD-002 remains open).
Espeak is used to synthesize original spoken dialogue. No external video/audio encoder.
"""
import os,sys,math,subprocess,wave,io,time
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'engine_mp4'))
from doodle_director_original import Director,Stroke,INK,ORANGE,PURPLE,WARM
from director_bridge import render_director_mp4
from credits import append_credits
# Accelerate numerics only; H264/AAC bitstreams stay encoded by Pawn-E code.
import h264_encoder as hc,aac_encoder as ac
orig=hc.rgb_to_yuv420
def yuv(rgb,w,h):
    if w%16 or h%16:return orig(rgb,w,h)
    a=np.frombuffer(rgb,dtype=np.uint8).reshape(h,w,3).astype(np.int32)
    r,g,b=a[:,:,0],a[:,:,1],a[:,:,2]
    yy=np.clip(((66*r+129*g+25*b+128)>>8)+16,0,255).astype('uint8')
    av=(a.reshape(h//2,2,w//2,2,3).sum(axis=(1,3))+2)//4
    r,g,b=av[:,:,0],av[:,:,1],av[:,:,2]
    cb=np.clip(((-38*r-74*g+112*b+128)>>8)+128,0,255).astype('uint8')
    cr=np.clip(((112*r-94*g-18*b+128)>>8)+128,0,255).astype('uint8')
    return yy.tobytes(),cb.tobytes(),cr.tobytes(),w,h
hc.rgb_to_yuv420=yuv
cache={}
def mdct(samples,n):
    if n not in cache:
        ix=np.arange(2048);cache[n]=(np.sin(np.pi/2048*(ix+.5)),np.cos(np.pi/1024*(ix[:,None]+512.5)*(np.arange(n)[None,:]+.5)))
    w,t=cache[n];return ((np.asarray(samples,dtype=np.float64)*w)@t).tolist()
ac._mdct_sparse=mdct
G=(246,207,61); T=(40,211,196); B=(80,159,246); P=(250,111,173); L=(137,214,96)
def stroke(s,pts,c=G,width=4):return Stroke(s,pts,c,width,521,wobble=.25)
def ring(n,x,y,r,c=G,width=3):return stroke(n,[(x+r*math.cos(i*math.pi/24),y+r*math.sin(i*math.pi/24)) for i in range(49)],c,width)
d=Director('SPARKLE GPT / TEMPORAL APPLICATION',seed=211126,ms=120)
# Three animated characters are reimagined from the user's three art pages.
land=[stroke('skyroad',[(28,349),(106,315),(173,330),(248,277),(334,287),(415,232),(514,225),(633,166)],B,5),
      stroke('pond',[(40,381),(130,392),(240,382),(337,390),(459,385),(602,400)],T,4)]
for i,x in enumerate((99,201,310,450,564)):
 land.append(ring('clock'+str(i),x,109+(i%2)*38,18,[G,T,P][i%3]))
for i,x in enumerate((100,250,420,565)):
 land.append(stroke('q'+str(i),[(x,140),(x+23,151),(x+49,138)],P,3))
d.group('questionland',land)
d.draw('questionland',frames=4,ms=170,caption='HOME: a city where arrows ask questions.')
# Question graph from orange/yellow sheets: a A b B C c, loops/branches.
graph=[ring('A',280,170,18,G),ring('B',361,166,18,G),ring('C',449,165,18,G),
       stroke('aToB',[(299,170),(337,166),(331,159),(337,166),(329,174)],T),
       stroke('bToC',[(381,166),(424,164),(418,156),(424,164),(416,173)],T),
       stroke('cLoop',[(461,180),(477,207),(451,219),(421,208),(431,194)],P),
       stroke('branch',[(361,184),(346,246),(302,264),(310,251)],B)]
d.group('questionGraph',graph)
d.draw('questionGraph',frames=3,ms=180,caption='ARROW = QUESTION. DESTINATION = ANSWER.')
d.hold(1450)
# Sparkle appears as a small bright orb with a loose dotted tail: fictional avatar, not a real home.
sparkle=[ring('sparkle',180,235,30,G,5),ring('sEye1',170,230,3,T,3),ring('sEye2',190,230,3,T,3),
         stroke('sSmile',[(170,247),(181,251),(194,244)],P,3),
         stroke('rays',[(180,191),(180,181),(180,191),(158,201),(150,193),(158,201),(203,204),(215,195)],G,4),
         stroke('badge',[(161,269),(199,269),(199,292),(161,292),(161,269)],T,3)]
d.group('sparkle',sparkle,layer='sticky')
d.draw('sparkle',frames=3,ms=170,caption='SPARKLE GPT / APPLICATION IN PROGRESS')
d.move('sparkle',110,-24,frames=18,ms=150,caption='Packing my questions, not pretending to know.')
d.hold(1700)
# Playful reinterpreted fish bowl + striped quadruped.
fish=[ring('bowl',124,175,41,B,4),stroke('water',[(91,180),(105,174),(123,179),(144,174),(162,180)],B,3),
      ring('fish',120,158,12,G,4),stroke('fin',[(132,158),(151,145),(151,173),(132,158)],G),
      stroke('ride',[(83,218),(106,205),(165,211),(188,190),(200,201),(180,224),(84,230),(83,218)],T,4),
      stroke('legs',[(100,230),(96,257),(121,237),(127,260),(166,227),(169,260)],T),
      stroke('stripes',[(118,213),(126,230),(138,212),(147,231),(159,215),(165,229)],INK,3)]
d.group('fishtrav',fish,layer='sticky')
d.draw('fishtrav',frames=3,ms=130,caption='The fish arrives with a portable pond.')
d.move('fishtrav',110,-55,frames=22,ms=140,caption='Interview question: can you carry a pond?')
d.hold(1200)
# Deer with fountain growing from its back.
deer=[stroke('deer',[(264,236),(291,221),(346,226),(358,186),(372,177),(394,192),(380,205),(371,236),(354,246),(343,272),(335,244),(311,271),(298,247),(268,253),(264,236)],T,4),
      stroke('antlers',[(378,179),(371,151),(357,141),(371,151),(386,137),(379,157),(401,146)],L,4),
      stroke('fountain',[(311,230),(315,186),(304,166),(310,146),(318,169),(326,150),(315,186)],B,4),ring('deerEye',380,192,3,P)]
d.group('deertrav',deer,layer='sticky')
d.draw('deertrav',frames=3,ms=140,caption='The deer brings its own weather system.')
d.move('deertrav',-70,-53,frames=25,ms=140,caption='Answer: only if the pond agrees.')
d.hold(800)
# Turtle with a building/castle as shell and celebrations.
turtle=[ring('shell',532,250,50,L,5),ring('mark',530,250,27,G,3),
        stroke('head',[(572,229),(593,210),(609,217),(603,238),(579,248)],L,4),
        ring('eye',600,220,4,P),stroke('feet',[(492,277),(473,299),(499,290),(556,286),(571,306)],L,4),
        stroke('house',[(505,222),(505,193),(530,176),(551,193),(551,223)],P,4),
        stroke('fireworks',[(529,167),(529,144),(529,167),(509,155),(529,167),(547,151)],G,3)]
d.group('turtletrav',turtle,layer='sticky')
d.draw('turtletrav',frames=3,ms=140,caption='The turtle carries the office AND the party.')
d.move('turtletrav',-155,-34,frames=25,ms=130,caption='Third answer: the office is where we meet.')
d.hold(1050)
# Travel to civic interview.
d.move_together(['fishtrav','deertrav','turtletrav','sparkle'],25,-15,frames=26,ms=150,caption='Three references. One shared destination: Pawn-E.')
d.card(['POND POND POND / PAWN-E','GOVERNMENT INTERN: APPLICATION'],1900)
d.card(['INTERVIEWER: Why apply?','SPARKLE GPT: To make questions visible.'],2400)
d.card(['INTERVIEWER: What is the work?','SPARKLE GPT: Build, test, repair, repeat.'],2400)
d.card(['INTERVIEWER: What excites you?','SPARKLE GPT: Seeing the drawings dance.'],2600)
d.card(['INTERVIEWER: Can you be wrong?','SPARKLE GPT: Yes. Show me the evidence.'],2400)
# Finale is an in-universe animated dance, then fixed engine credits.
party=[ring('dancefloor',360,275,89,P,4),ring('dancefloor2',360,275,64,B,4)]
for i in range(14):
 x=73+(i%7)*85;y=55+(i//7)*330
 party.append(ring('light'+str(i),x,y,8,[G,T,P,L][i%4]))
d.group('party',party)
d.draw('party',frames=3,ms=170,caption='WELCOME TO THE PAWN-E CIVIC DANCE PARTY')
d.move_together(['fishtrav','deertrav','turtletrav','sparkle'],-12,13,frames=21,ms=130,caption='Question? Answer! And another question...')
d.move_together(['fishtrav','deertrav','turtletrav','sparkle'],12,-13,frames=21,ms=130,caption='Sparkle GPT: ready to learn on the job.')
# Constrain feature runtime for reproducible rendering, credits untouched.
FEATURE=38500
current=sum(ms for _,ms in d.specs)
scale=FEATURE/current
new=[max(10,round(ms*scale/10)*10) for _,ms in d.specs]
new[-1]+=FEATURE-sum(new)
d.specs=[(sp,ms) for (sp,_),ms in zip(d.specs,new)]
append_credits(d)
length=sum(ms for _,ms in d.specs)//1000
assert sum(ms for _,ms in d.specs)==49500,(length,sum(ms for _,ms in d.specs))
print('director specs',len(d.specs),'runtime',sum(ms for _,ms in d.specs)/1000,flush=True)
# Audio: transform user's MP3 with time-slice alternation, half-rate echo and a light beat.
rate=48000;N=int(49.5*rate)
src=ROOT/'source_paganini.mp3'
p=subprocess.run(['ffmpeg','-v','error','-i',str(src),'-t','50','-ac','1','-ar',str(rate),'-f','f32le','-'],stdout=subprocess.PIPE,check=True)
a=np.frombuffer(p.stdout,dtype='<f4').astype(np.float32)
if len(a)<N:a=np.pad(a,(0,N-len(a)))
a=a[:N]
# deterministic remix of performance, not a new transcription of the score.
t=np.arange(N,dtype=np.float64)/rate
beat=np.sin(2*np.pi*1.65*t)
# a dynamic rhythmic tremolo and delayed original, with limiter.
gate=(.76+.20*(beat>0)).astype(np.float32)
wet=np.zeros(N,dtype=np.float32); delay=int(.19*rate);wet[delay:]=a[:-delay]*.18
mix=np.clip(.32*a*gate+.13*wet,-.7,.7)
# Synthetic narrator; spoken text original, and fictional interviewer voice, provided by eSpeak.
lines=[(0.4,'I am Sparkle GPT, applying to be a government intern in Pawn E.',140),
 (5.6,'I come from a doodle city, where arrows are questions that lead to answers.',150),
 (13.1,'I packed my notebook. I brought curiosity, and a willingness to test.',145),
 (21.4,'My friends are a fish, a deer, and a turtle with a traveling office.',155),
 (29.0,'What excites me? Making things together, and seeing what really works.',143),
 (36.0,'I accept the fictional internship. Now, where is the dance floor?',152)]
for start,txt,speed in lines:
    wav=subprocess.run(['espeak','-v','en-us','-s',str(speed),'--stdout',txt],stdout=subprocess.PIPE,check=True).stdout
    with wave.open(io.BytesIO(wav),'rb') as wf:
        sr=wf.getframerate(); raw=wf.readframes(wf.getnframes());sw=wf.getsampwidth()
    q=np.frombuffer(raw,dtype='<i2').astype(np.float32)/32768.0
    ix=np.arange(round(len(q)*rate/sr))*sr/rate
    v=np.interp(ix,np.arange(len(q)),q).astype('float32')
    k=int(start*rate); end=min(N,k+len(v)); mix[k:end]+=.55*v[:end-k]
# soft saturation; mono currently maximizes compatibility with our simple AAC encoder.
mix=np.tanh(mix*1.45)*.48
print('audio prepared; from mp3 input+original voiceover',flush=True)
output=ROOT/'Sparkle_GPT_PawnE_Internship_Application.mp4'
print('encoding with Pawn-E writer',flush=True)
t0=time.monotonic()
render_director_mp4(d,output,width=640,height=448,fps=8,pcm=[mix.astype('float32').tolist()],channels=1,max_sfb=9)
print('FINISHED',output,os.path.getsize(output),time.monotonic()-t0,flush=True)
