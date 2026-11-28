"""Deterministic video-only demo, built with our encoder and MP4 muxer only.
Use: python demo.py /ascii/path/to/output.mp4
No external tools used during creation. Decoder tools are optional for review.
"""
import sys
from h264_encoder import H264Encoder
from mp4_writer import MP4Writer

def frame(w,h,step):
    # Original synthetic animated block, with sharp lines and a moving ring.
    cx=18+(step*9)%(w-36)
    cy=h//2
    b=bytearray(w*h*3)
    for y in range(h):
        for x in range(w):
            ring= 12**2 < (x-cx)**2+(y-cy)**2 < 20**2
            p=3*(y*w+x)
            if ring:
                b[p:p+3]=bytes((255,175,45))
            elif (x//12+y//12+step//3)%2:
                b[p:p+3]=bytes((20,35,100))
            else:
                b[p:p+3]=bytes((55,140,195))
    return bytes(b)

def main(path):
    w,h,fps=160,96,12
    e=H264Encoder(w,h,fps)
    with MP4Writer() as m:
        track=m.add_h264_track(w,h,fps,e.sps,e.pps)
        for i in range(36):
            m.add_sample(track,e.encode_rgb24(frame(w,h,i),i),1)
        m.write(path)
    print(path)

if __name__=='__main__':
    main(sys.argv[1] if len(sys.argv)>1 else 'pawne_h264_step2.mp4')
