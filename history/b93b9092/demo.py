"""Audio-only MP4 demo authored by Pawn-E's AAC encoder, no external encoder."""
import math
from pathlib import Path
from aac_encoder import AACLCEncoder
from mp4_writer import MP4Writer

RATE=48000
FRAMES=141  # 3.008 seconds
NOTES=(220.,330.,440.,554.37,659.25,440.,330.,220.)

def main():
    enc=AACLCEncoder(channels=2,max_sfb=30)
    path=Path(__file__).with_name('pawne_step03_original_audio.mp4')
    with MP4Writer() as writer:
        tid=writer.add_aac_track(RATE,2,enc.audio_specific_config)
        for frame in range(FRAMES):
            channels=[[],[]]
            for i in range(1024):
                t=(frame*1024+i)/RATE
                n=NOTES[int(t*2.7)%len(NOTES)]
                a=.17*math.sin(2*math.pi*n*t)
                b=.11*math.sin(2*math.pi*(n*1.5)*t)
                beat=t*2
                thump=.10*math.exp(-20*(beat%1))*math.sin(2*math.pi*90*t)
                channels[0].append(a+thump)
                channels[1].append(b+thump)
            writer.add_sample(tid,enc.encode(channels),1024)
        writer.write(path)
    print(path)

if __name__ == '__main__': main()
