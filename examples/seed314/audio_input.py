import os,wave,array
from pathlib import Path
P=Path(__file__).parent
SOUND=P/'song.wav'
# Source PCM comes from the uploaded v1.0 song, unchanged in order.
def make_pcm(n):
    offset=int(os.environ.get('PAWNE_SEGMENT','0'))*48*48000
    with wave.open(str(SOUND),'rb') as w:
        total=w.getnframes();out=array.array('h'); pos=offset%total
        while len(out)<n:
            w.setpos(pos)
            got=w.readframes(min(n-len(out),total-pos))
            piece=array.array('h');piece.frombytes(got);out.extend(piece)
            pos=(pos+len(piece))%total
    return [[v/32768.0 for v in out[:n]]]
