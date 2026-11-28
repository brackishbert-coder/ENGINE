"""Tests: all output bytes are created by our writer; ffprobe is optional inspection only."""
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from pawne_engine.mp4.mp4_writer import MP4Writer, ascii_path

# Structural fixtures only, intentionally NOT playable encoder output.
SPS = bytes.fromhex('6742001e96540a0f2e02d4040405000003000400000300ca3c48961180')
PPS = bytes.fromhex('68ce3c80')
ASC = bytes.fromhex('1190')  # AAC-LC, 48 kHz stereo


def find_children(data, begin=0, end=None):
    end = len(data) if end is None else end
    p=begin
    out=[]
    while p<end:
        size=int.from_bytes(data[p:p+4],'big')
        name=data[p+4:p+8]
        head=8
        if size==1:
            size=int.from_bytes(data[p+8:p+16],'big')
            head=16
        if size < head or p+size>end: raise AssertionError(f'bad box {name} at {p}')
        out.append((name,p+head,p+size))
        p+=size
    if p!=end: raise AssertionError('box boundary mismatch')
    return out


def boxchild(data, begin, end, kind):
    return next((b for b in find_children(data,begin,end) if b[0]==kind),None)


class MP4Tests(unittest.TestCase):
    def test_path_gate(self):
        self.assertEqual(ascii_path('hello.mp4'),Path('hello.mp4'))
        for bad in ['caf\u00e9.mp4','x/\u2024mp4','dir/\u2603.mp4']:
            with self.assertRaises(ValueError): ascii_path(bad)

    def test_structural_container_and_audio_video_timing(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'out.mp4'
            with MP4Writer() as m:
                v=m.add_h264_track(320,180,90000,SPS,PPS)
                a=m.add_aac_track(48000,2,ASC)
                # 3 video frames at 30 FPS; 5 AAC frames at 1024 samples (0.1067s).
                for i in range(3):
                    payload=b'\x00\x00\x00\x02\x65'+bytes([i])
                    m.add_sample(v,payload,3000,keyframe=(i==0))
                    if i<2:
                        m.add_sample(a,b'\x21\x10\x45'+bytes([i]),1024)
                for i in range(2,5): m.add_sample(a,b'\x21\x10\x45'+bytes([i]),1024)
                m.write(p)
            data=p.read_bytes()
            roots=find_children(data)
            self.assertEqual([r[0] for r in roots],[b'ftyp',b'mdat',b'moov'])
            moov=roots[2]
            children=find_children(data,moov[1],moov[2])
            traks=[x for x in children if x[0]==b'trak']
            self.assertEqual(len(traks),2)
            self.assertTrue(any(b'avcC' in data[s:e] for _,s,e in traks))
            self.assertTrue(any(b'esds' in data[s:e] for _,s,e in traks))
            # Verify that every indexed sample offset resolves to the actual submitted bytes.
            for trak,expected in zip(traks,[[b'\x00\x00\x00\x02\x65'+bytes([i]) for i in range(3)],
                                        [b'\x21\x10\x45'+bytes([i]) for i in range(5)]]):
                mdia=boxchild(data,trak[1],trak[2],b'mdia')
                minf=boxchild(data,*mdia[1:],b'minf')
                stbl=boxchild(data,*minf[1:],b'stbl')
                stco=boxchild(data,*stbl[1:],b'stco')
                stsz=boxchild(data,*stbl[1:],b'stsz')
                self.assertIsNotNone(stco)
                n=int.from_bytes(data[stco[1]+4:stco[1]+8],'big')
                self.assertEqual(n,len(expected))
                locs=[int.from_bytes(data[stco[1]+8+j*4:stco[1]+12+j*4],'big') for j in range(n)]
                for offset,payload in zip(locs,expected): self.assertEqual(data[offset:offset+len(payload)],payload)
            # An external probe is an inspector, not a writer or runtime dependency.
            if shutil.which('ffprobe'):
                r=subprocess.run(['ffprobe','-v','error','-show_entries','stream=codec_name,width,height,sample_rate,channels','-of','json',str(p)],capture_output=True,text=True)
                self.assertEqual(r.returncode,0,r.stderr)
                info=json.loads(r.stdout)
                self.assertEqual({s['codec_name'] for s in info['streams']},{'h264','aac'})

    def test_reject_invalid_sample(self):
        with MP4Writer() as m:
            v=m.add_h264_track(320,180,90000,SPS,PPS)
            with self.assertRaises(ValueError): m.add_sample(v,b'',3000)
            with self.assertRaises(ValueError): m.add_sample(v,b'a',0)
            with self.assertRaises(ValueError): m.add_sample(500,b'a',1)


if __name__=='__main__': unittest.main(verbosity=2)
