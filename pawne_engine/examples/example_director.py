"""Proof that the unchanged Doodle Director directly drives the owned MP4 encoder."""
import math
from pathlib import Path
from doodle_director.doodle_director import Director, Stroke, INK, ORANGE, PURPLE
from pawne_engine.mp4.director_bridge import render_director_mp4


def build_director():
    d=Director('Pawn-E: Director / MP4',seed=918,ms=125)
    d.group('ground',[Stroke('ground',[(65,310),(660,310)],INK,2,918)])
    d.group('traveler',[Stroke('head',[(145+25*math.cos(t*math.pi/24),260+25*math.sin(t*math.pi/24)) for t in range(49)],ORANGE,3,918),
                        Stroke('body',[(145,285),(145,325)],PURPLE,3,918)],layer='sticky')
    d.draw('ground',frames=3,ms=125)
    d.draw('traveler',frames=3,ms=125,caption='A traveler reaches Pawn-E.')
    d.move('traveler',180,0,frames=8,ms=125,caption='The sticky traveler moves.')
    d.hold(250)
    return d


def tone(n):
    return [[0.11*math.sin(2*math.pi*f*k/48000) for k in range(n)] for f in (220,330)]

if __name__=='__main__':
    path=render_director_mp4(build_director(),Path(__file__).with_name('pawne_step06_director_mp4.mp4'),fps=12,width=720,height=480,pcm_provider=tone)
    print(path)
