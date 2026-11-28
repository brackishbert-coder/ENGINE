import struct
import tempfile
import unittest
from pathlib import Path
from av_engine import AVSpec, encode_av
from mp4_writer import ascii_path

class TestAVEngine(unittest.TestCase):
    def setUp(self):
        self.spec=AVSpec(32,32,10,channels=1,max_sfb=4)
        self.rgb=[bytes((20,40,150))*(32*32) for _ in range(2)]
        self.pcm=[[0.0]*10240]  # 2 frames / 10fps -> 9600 samples + allowed 640 tail
    def test_both_tracks_and_order(self):
        with tempfile.TemporaryDirectory() as temp:
            dest=Path(temp)/'av.mp4'
            encode_av(dest,self.spec,self.rgb,self.pcm)
            data=dest.read_bytes()
            for atom in (b'ftyp',b'mdat',b'moov',b'avc1',b'mp4a',b'avcC',b'esds',b'stts'):
                self.assertIn(atom,data)
    def test_audio_short(self):
        with tempfile.TemporaryDirectory() as temp:
            with self.assertRaisesRegex(ValueError,'cover'):
                encode_av(Path(temp)/'av.mp4',self.spec,self.rgb,[[0.]*5000])
    def test_bad_image(self):
        with self.assertRaisesRegex(ValueError,'invalid RGB24'):
            encode_av('a.mp4',self.spec,[b'bad'],self.pcm)
    def test_bad_path(self):
        with self.assertRaises(ValueError):
            ascii_path('/tmp/mus\u00edc.mp4')
    def test_bad_channels(self):
        with self.assertRaises(ValueError):
            AVSpec(32,32,10,channels=3)

if __name__=='__main__':unittest.main()
