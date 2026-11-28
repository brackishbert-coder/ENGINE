# HIGH-LEVEL, OUT-OF-SYSTEM WORK
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

import numpy as np

from pawne_engine.mp4.av_engine import AVSpec, encode_av
from pawne_engine.mp4.h264_encoder import rgb_to_yuv420, rgb_to_yuv420_reference
from pawne_engine.mp4.h264_motion import MotionEncoder, luma_phases, rgb_to_yuv420_np
from pawne_engine.mp4.mp4_writer import MP4Writer

W, H = 96, 64


def world():
    rng = np.random.default_rng(5)
    im = np.zeros((200, 400, 3), np.uint8)
    for _ in range(60):
        x, y = rng.integers(0, 370), rng.integers(0, 180)
        im[y:y + rng.integers(3, 20), x:x + rng.integers(3, 30)] = rng.integers(40, 255, 3)
    im[:, ::37] = (0, 200, 0)
    return im


WORLD = world()


def frame(n, pan=3.4):
    ox = int(n * pan)
    im = WORLD[10:10 + H, ox:ox + W].copy()
    im[20:28, (n * 5) % 80:(n * 5) % 80 + 8] = (255, 0, 0)
    return im.tobytes()


def decode(path, count):
    r = subprocess.run(["ffmpeg", "-v", "error", "-xerror", "-i", str(path), "-map", "0:v:0", "-pix_fmt", "yuv420p",
                        "-f", "rawvideo", "-"], capture_output=True)
    assert r.returncode == 0, r.stderr.decode(errors="replace")
    return np.frombuffer(r.stdout, np.uint8).reshape(count, -1)


class Colour(unittest.TestCase):
    def test_numpy_conversion_matches_the_original(self):
        rgb = np.random.default_rng(1).integers(0, 256, 100 * 60 * 3, dtype=np.uint8).tobytes()
        a, b = rgb_to_yuv420_reference(rgb, 100, 60), rgb_to_yuv420_np(rgb, 100, 60)
        self.assertEqual(rgb_to_yuv420(rgb, 100, 60), a)
        self.assertTrue(all(a[i] == b[i].tobytes() for i in range(3)))
        self.assertEqual((a[3], a[4]), (b[3], b[4]))


class Interpolation(unittest.TestCase):
    def test_whole_pixel_phase_is_the_plane_and_flat_stays_flat(self):
        p = np.random.default_rng(2).integers(0, 256, (40, 48), dtype=np.uint8)
        ph = luma_phases(p)
        self.assertTrue(np.array_equal(ph[0][0], p))
        flat = luma_phases(np.full((40, 48), 77, np.uint8))
        for fy in range(4):
            for fx in range(4):
                self.assertTrue((flat[fy][fx] == 77).all())

    def test_half_pel_of_a_ramp_is_between_neighbours(self):
        p = np.tile(np.arange(0, 192, 4, dtype=np.uint8), (40, 1))      # 48 columns, step 4
        ph = luma_phases(p)
        self.assertTrue((ph[0][2][10:30, 10:40] == p[10:30, 10:40].astype(int) + 2).all())


class Options(unittest.TestCase):
    def test_bad_options(self):
        with self.assertRaises(ValueError): MotionEncoder(W, H, 12, tolerance=-1)
        with self.assertRaises(ValueError): MotionEncoder(W, H, 12, keyframe_interval=0)
        with self.assertRaises(ValueError): MotionEncoder(W, H, 12, search=99)

    def test_long_keyframe_interval_allowed(self):
        enc = MotionEncoder(W, H, 12, keyframe_interval=120)
        keys = [enc.encode_frame(frame(n))[1] for n in range(5)]
        self.assertEqual(keys, [True, False, False, False, False])

    def test_static_picture_is_tiny(self):
        enc = MotionEncoder(W, H, 12)
        idr, _ = enc.encode_frame(frame(0))
        p, _ = enc.encode_frame(frame(0))
        self.assertLess(len(p), 40)


@unittest.skipUnless(shutil.which("ffmpeg"), "independent decoder unavailable")
class AgainstOutsideDecoder(unittest.TestCase):
    def run_case(self, tol, pan):
        enc = MotionEncoder(W, H, 12, keyframe_interval=40, tolerance=tol)
        count, recon, src, sizes = 24, [], [], []
        with tempfile.TemporaryDirectory() as t, MP4Writer() as w:
            tid = w.add_h264_track(W, H, 12, enc.sps, enc.pps)
            for n in range(count):
                f = frame(n, pan)
                data, key = enc.encode_frame(f)
                w.add_sample(tid, data, 1, keyframe=key)
                recon.append(np.concatenate([a.ravel() for a in enc.reference]))
                src.append(np.concatenate([a.ravel() for a in rgb_to_yuv420_np(f, W, H)[:3]]))
                sizes.append(len(data))
            path = Path(t) / "m.mp4"
            w.write(path)
            raw = decode(path, count)
        return raw, recon, src, sizes, enc

    def test_decoder_reproduces_encoder_reconstruction(self):
        for tol, pan in ((0, 3), (0, 3.4), (2.0, 3.4)):
            raw, recon, src, sizes, enc = self.run_case(tol, pan)
            for n in range(len(raw)):
                self.assertTrue(np.array_equal(raw[n], recon[n]), f"tol {tol} pan {pan} frame {n}")

    def test_zero_tolerance_is_exact(self):
        raw, recon, src, sizes, enc = self.run_case(0, 3.4)
        for n in range(len(raw)):
            self.assertTrue(np.array_equal(raw[n], src[n]))

    def test_tolerance_bounds_the_error_and_saves_bytes(self):
        _, recon0, src0, sizes0, _ = self.run_case(0, 3.4)
        raw, recon, src, sizes, enc = self.run_case(2.0, 3.4)
        self.assertLess(sum(sizes), sum(sizes0))
        for n in range(len(raw)):
            self.assertLessEqual(int(np.abs(recon[n].astype(int) - src[n].astype(int)).max()), enc.max_error)
        self.assertGreater(enc.stats["moved"], 0)

    def test_av_engine_with_motion(self):
        spec = AVSpec(W, H, 12, channels=1, max_sfb=4, motion=True, motion_tolerance=2.0)
        frames = [frame(n) for n in range(12)]
        pcm = [[0.0] * (12 * 48000 // 12)]
        with tempfile.TemporaryDirectory() as t:
            out = Path(t) / "av.mp4"
            encode_av(out, spec, frames, pcm)
            self.assertEqual(decode(out, 12).shape[0], 12)


if __name__ == "__main__":
    unittest.main()
