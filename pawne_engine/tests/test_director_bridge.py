import tempfile
import unittest
from pathlib import Path
from doodle_director.doodle_director import Director, Stroke
from pawne_engine.mp4.director_bridge import director_rgb_frames,render_director_mp4

class TestDirectorBridge(unittest.TestCase):
    def make_director(self):
        d=Director('Test',ms=125,seed=7)
        d.group('ink',[Stroke('line',[(90,100),(250,130)],scene_seed=7)])
        d.draw('ink',frames=4,ms=125)
        d.hold(500)
        return d
    def test_native_output_defaults(self):
        from inspect import signature
        params=signature(render_director_mp4).parameters
        self.assertEqual((params['width'].default,params['height'].default,params['fps'].default),(720,480,12))
    def test_frame_count_and_shape(self):
        frames=director_rgb_frames(self.make_director(),32,32,8)
        self.assertEqual(len(frames),8)
        self.assertTrue(all(len(f)==32*32*3 for f in frames))
    def test_timeline_changes_frames(self):
        frames=director_rgb_frames(self.make_director(),64,48,8)
        self.assertGreater(len(set(frames)),1)
    def test_real_mp4(self):
        with tempfile.TemporaryDirectory() as tmp:
            out=render_director_mp4(self.make_director(),Path(tmp)/'movie.mp4',fps=8,width=32,height=32)
            body=out.read_bytes()
            self.assertTrue(body.startswith(b'\x00\x00'))
            for box in (b'moov',b'mdat',b'avc1',b'mp4a'):
                self.assertIn(box,body)
    def test_non_ascii_path_rejected(self):
        with self.assertRaises(ValueError):
            render_director_mp4(self.make_director(),'vid\u00e9o.mp4',fps=8,width=32,height=32)

if __name__=='__main__':unittest.main()
