"""AAC-LC byte stream tests and optional independent decode check.

No dependency is used to ENCODE. The independent decoder is only an optional QA check.
"""
import math
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from pawne_engine.mp4.aac_encoder import AACLCEncoder, asc, encode_silence, encode_spectral
from pawne_engine.mp4.mp4_writer import MP4Writer


class Tests(unittest.TestCase):
    def test_audio_specific_config(self):
        self.assertEqual(asc(1),bytes.fromhex('1188'))
        self.assertEqual(asc(2),bytes.fromhex('1190'))

    def test_empty_single_channel(self):
        self.assertEqual(encode_silence(1),bytes.fromhex('00c80007'))

    def test_spectral_quantized_frame(self):
        q=[0]*1024; q[0]=1
        b=encode_spectral([q],gain=150,max_sfb=1)
        self.assertTrue(b and isinstance(b,bytes))
        with self.assertRaisesRegex(ValueError,'unsupported'):
            q[1]=1; encode_spectral([q],150,1)

    def test_encoder_pcm_validation(self):
        enc=AACLCEncoder()
        with self.assertRaisesRegex(ValueError,'1024'): enc.encode([[0.]*1023])
        self.assertTrue(enc.encode([[0.]*1024]))

    def test_ascii_guard(self):
        from pawne_engine.mp4.mp4_writer import ascii_path
        with self.assertRaises(ValueError): ascii_path('hi_\u2603.mp4')
        self.assertEqual(str(ascii_path('ascii.mp4')),'ascii.mp4')

    @unittest.skipUnless(shutil.which('ffmpeg') and shutil.which('ffprobe'), 'independent decoder not installed')
    def test_decode_tone_and_stereo(self):
        # Separate codecs: own AAC encoder and MP4 muxer, external tool only DECODES output.
        for nch in (1,2):
            with self.subTest(channels=nch), tempfile.TemporaryDirectory() as tmp:
                enc=AACLCEncoder(nch, max_sfb=24)
                target=Path(tmp)/'own_encoded.mp4'
                with MP4Writer() as w:
                    tid=w.add_aac_track(48000,nch,enc.audio_specific_config)
                    for f in range(16):
                        block=[]
                        for c in range(nch):
                            freq=440 if c==0 else 660
                            block.append([.35*math.sin(2*math.pi*freq*(f*1024+i)/48000) for i in range(1024)])
                        w.add_sample(tid,enc.encode(block),1024)
                    w.write(target)
                check=subprocess.run(['ffmpeg','-hide_banner','-v','error','-i',str(target),'-f','f32le','-acodec','pcm_f32le','-'],stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=20)
                self.assertEqual(check.returncode,0,check.stderr.decode())
                from array import array
                samples=array('f'); samples.frombytes(check.stdout)
                self.assertEqual(len(samples),16*1024*nch)
                peak=max(abs(x) for x in samples)
                self.assertTrue(0.005<peak<2.,peak)


if __name__=='__main__': unittest.main()
