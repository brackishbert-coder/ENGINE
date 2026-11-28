# HIGH-LEVEL, OUT-OF-SYSTEM WORK
"""Reading an MP4 the engine wrote, and joining pieces into one film without re-encoding."""
import tempfile
import unittest
from pathlib import Path

import numpy as np

from pawne_engine.mp4.av_engine import AVSpec, encode_av
from pawne_engine.mp4.mp4_join import JoinError, join
from pawne_engine.mp4.mp4_read import read, samples_of

W, H, FPS = 96, 64, 10


def a_film(path, frames=6, seed=1, width=W, height=H):
    rng = np.random.default_rng(seed)
    pics = [rng.integers(0, 256, (height, width, 3), dtype=np.uint8).tobytes() for _ in range(frames)]
    pcm = [np.zeros(48000 * frames // FPS, np.float32) + 0.01, np.zeros(48000 * frames // FPS, np.float32)]
    spec = AVSpec(width, height, FPS, transform=True, qp=30, keyframe_interval=1000)
    return encode_av(path, spec, pics, pcm, frame_count=frames)


class Reading(unittest.TestCase):
    def test_tracks_and_samples_come_back(self):
        with tempfile.TemporaryDirectory() as t:
            p = a_film(Path(t, "one.mp4"), frames=5)
            f = read(p)
            v, a = f.track("video"), f.track("audio")
            self.assertEqual((v.width, v.height, v.timescale), (W, H, FPS))
            self.assertEqual(len(v.samples), 5)
            self.assertEqual(v.duration, 5)
            self.assertTrue(v.samples[0][3], "the first picture must be a keyframe")
            self.assertEqual(a.sample_rate, 48000)
            self.assertEqual(a.channels, 2)
            self.assertTrue(len(a.asc) >= 2)
            self.assertEqual(sum(1 for _ in samples_of(p, v)), 5)


class Joining(unittest.TestCase):
    def test_pieces_are_carried_across_byte_for_byte(self):
        with tempfile.TemporaryDirectory() as t:
            one = a_film(Path(t, "one.mp4"), frames=4, seed=1)
            two = a_film(Path(t, "two.mp4"), frames=6, seed=2)
            out, counts = join([one, two], Path(t, "all.mp4"), quiet=True)
            self.assertEqual(counts["video samples"], 10)
            back = read(out)
            got = [d for d, _, _, _ in samples_of(out, back.track("video"))]
            want = ([d for d, _, _, _ in samples_of(one, read(one).track("video"))] +
                    [d for d, _, _, _ in samples_of(two, read(two).track("video"))])
            self.assertEqual(got, want)
            keys = [i for i, s in enumerate(back.track("video").samples) if s[3]]
            self.assertEqual(keys, [0, 4], "each piece must still start on a keyframe")
            self.assertEqual(back.track("video").duration, 10)

    def test_one_piece_joins_to_a_copy_of_itself(self):
        with tempfile.TemporaryDirectory() as t:
            one = a_film(Path(t, "one.mp4"), frames=3)
            out, counts = join([one], Path(t, "same.mp4"), quiet=True)
            self.assertEqual(counts["video samples"], 3)
            self.assertEqual([d for d, _, _, _ in samples_of(out, read(out).track("video"))],
                             [d for d, _, _, _ in samples_of(one, read(one).track("video"))])

    def test_different_sizes_are_refused_in_plain_words(self):
        with tempfile.TemporaryDirectory() as t:
            one = a_film(Path(t, "one.mp4"), frames=3)
            two = a_film(Path(t, "two.mp4"), frames=3, width=W + 16)
            with self.assertRaises(JoinError) as c:
                join([one, two], Path(t, "all.mp4"), quiet=True)
            self.assertIn("width", str(c.exception))

    def test_chapters_are_shifted_by_where_each_piece_starts(self):
        with tempfile.TemporaryDirectory() as t:
            rng = np.random.default_rng(3)
            pics = [rng.integers(0, 256, (H, W, 3), dtype=np.uint8).tobytes() for _ in range(5)]
            pcm = [np.zeros(24000, np.float32) + 0.01, np.zeros(24000, np.float32)]
            spec = AVSpec(W, H, FPS, transform=True, qp=30, keyframe_interval=1000)
            one = encode_av(Path(t, "one.mp4"), spec, pics, pcm, frame_count=5, chapters=[(0.0, "first")])
            out, _ = join([one, one], Path(t, "all.mp4"), quiet=True)
            whens = [round(w, 2) for w, _ in read(out).chapters]
            self.assertEqual(whens, [0.0, 0.5], "the second piece's chapter must move to where it starts")


if __name__ == "__main__":
    unittest.main()
