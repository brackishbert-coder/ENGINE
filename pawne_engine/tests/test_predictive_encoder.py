"""Step 5 tests for genuine H.264 P-skip compression and reference pictures."""
from __future__ import annotations
import subprocess
import tempfile
import unittest
from pathlib import Path

from pawne_engine.mp4.h264_encoder import H264Encoder, H264PredictiveEncoder
from pawne_engine.mp4.mp4_writer import MP4Writer


def scene(width, height, n):
    out = bytearray(width * height * 3)
    x0 = 8 + (n // 2) * 8
    for y in range(height):
        for x in range(width):
            rgb = (249, 201, 36) if x0 <= x < x0 + 14 and 10 <= y < 27 else (15, 38, 82)
            o = (y * width + x) * 3
            out[o:o+3] = bytes(rgb)
    return bytes(out)


class PredictiveTests(unittest.TestCase):
    def test_skip_size_and_markers(self):
        enc = H264PredictiveEncoder(64, 48, 12, keyframe_interval=8)
        rgb = scene(64, 48, 0)
        idr, key = enc.encode_frame(rgb)
        p, key2 = enc.encode_frame(rgb)
        self.assertTrue(key)
        self.assertFalse(key2)
        self.assertEqual(idr[4] & 31, 5)
        self.assertEqual(p[4] & 31, 1)
        self.assertLess(len(p), len(idr) // 30)

    def test_periodic_keyframes(self):
        enc = H264PredictiveEncoder(32, 32, 10, keyframe_interval=3)
        rgb = scene(32, 32, 0)
        self.assertEqual([enc.encode_frame(rgb)[1] for _ in range(8)],
                         [True, False, False, True, False, False, True, False])

    def test_keyframe_interval_bounds(self):
        for invalid in (0, 17, -1):
            with self.assertRaises(ValueError):
                H264PredictiveEncoder(32, 32, 10, keyframe_interval=invalid)

    def test_lossless_relative_to_step4_yuv(self):
        """Independent decoding of dynamic P-skip stream equals all-IDR baseline."""
        if subprocess.run(['which', 'ffmpeg'], capture_output=True).returncode:
            self.skipTest('independent decoder unavailable')
        width, height, fps, count = 64, 48, 12, 20
        base = H264Encoder(width, height, fps)
        pred = H264PredictiveEncoder(width, height, fps, keyframe_interval=12)
        with tempfile.TemporaryDirectory(prefix='pawne_step5_') as temp:
            baseline_path = Path(temp) / 'baseline.mp4'
            compressed_path = Path(temp) / 'compressed.mp4'
            with MP4Writer() as writer:
                tid = writer.add_h264_track(width, height, fps, base.sps, base.pps)
                for n in range(count):
                    writer.add_sample(tid, base.encode_rgb24(scene(width,height,n),n), 1)
                writer.write(baseline_path)
            with MP4Writer() as writer:
                tid = writer.add_h264_track(width, height, fps, pred.sps, pred.pps)
                for n in range(count):
                    data, key = pred.encode_frame(scene(width,height,n))
                    writer.add_sample(tid, data, 1, keyframe=key)
                writer.write(compressed_path)
            raw = []
            for filename in (baseline_path, compressed_path):
                result = subprocess.run(
                    ['ffmpeg','-v','error','-xerror','-i',str(filename),
                     '-map','0:v:0','-pix_fmt','yuv420p','-f','rawvideo','-'],
                    capture_output=True)
                self.assertEqual(result.returncode,0,result.stderr.decode(errors='replace'))
                raw.append(result.stdout)
            self.assertEqual(raw[0],raw[1])
            self.assertEqual(len(raw[0]),count*width*height*3//2)
            self.assertLess(compressed_path.stat().st_size, baseline_path.stat().st_size * .75)


if __name__ == '__main__':
    unittest.main()
