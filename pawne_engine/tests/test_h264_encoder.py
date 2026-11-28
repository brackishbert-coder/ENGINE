import unittest
from pathlib import Path
import tempfile
import subprocess
import json
from pawne_engine.mp4.h264_encoder import H264Encoder, BitWriter, rgb_to_yuv420
from pawne_engine.mp4.mp4_writer import MP4Writer


def rgb_scene(w,h,n):
    return bytes(v for j in range(h) for i in range(w)
        for v in ((i*5+n*18)%256,(j*9+n*8)%256,((i+j)*5+n*11)%256))

class H264Tests(unittest.TestCase):
    def test_bit_writer(self):
        b=BitWriter(); b.ue(0); b.ue(1); b.ue(2); b.trailing()
        self.assertEqual(b.bytes(),bytes([0b10100111]))
    def test_lengths_and_path(self):
        e=H264Encoder(34,18,30)
        self.assertEqual(e.padw,48)
        self.assertEqual(e.padh,32)
        s=e.encode_rgb24(rgb_scene(34,18,0))
        self.assertEqual(s[4],0x65)
        self.assertEqual(int.from_bytes(s[:4],'big'),len(s)-4)
        self.assertGreater(len(s),48*32*3//2)
    def test_input_validation(self):
        e=H264Encoder(32,32)
        with self.assertRaises(ValueError): e.encode_rgb24(b'hello')
        with self.assertRaises(ValueError): H264Encoder(17,19)
    def test_encoder_independent_decode(self):
        # ffmpeg used for *verification only*, never for creating test video.
        try: subprocess.run(['ffmpeg','-version'],capture_output=True,check=True)
        except (FileNotFoundError,subprocess.CalledProcessError): self.skipTest('external decoder not installed')
        with tempfile.TemporaryDirectory(prefix='pawne_avc_') as td:
            target=Path(td)/'independent.mp4'
            e=H264Encoder(34,18,10)
            with MP4Writer() as m:
                t=m.add_h264_track(34,18,10,e.sps,e.pps)
                for i in range(4): m.add_sample(t,e.encode_rgb24(rgb_scene(34,18,i),i),1)
                m.write(target)
            info=subprocess.run(['ffprobe','-v','error','-show_entries','stream=codec_name,width,height,nb_frames','-of','json',str(target)],capture_output=True,text=True,check=True)
            stream=json.loads(info.stdout)['streams'][0]
            self.assertEqual(stream['codec_name'],'h264')
            self.assertEqual((stream['width'],stream['height']),(34,18))
            dec=subprocess.run(['ffmpeg','-v','error','-xerror','-i',str(target),'-f','rawvideo','-pix_fmt','rgb24','-'],capture_output=True)
            self.assertEqual(dec.returncode,0,dec.stderr.decode(errors='replace')[:1000])
            self.assertEqual(len(dec.stdout),4*34*18*3)
            self.assertGreater(len(set(dec.stdout)),20)

if __name__=='__main__': unittest.main()
