# HIGH-LEVEL, OUT-OF-SYSTEM WORK
"""The C P-slice writer must write exactly what the engine's own Python writes."""
import unittest

import numpy as np

from pawne_engine.mp4 import cavlc_fast
from pawne_engine.mp4 import cavlc_tables as T
from pawne_engine.mp4.build_cavlc_fast import HEADER, header_text
from pawne_engine.mp4.h264_transform import TransformEncoder

W, H, FRAMES = 320, 112, 6
REGIONS = ((0, 160), (160, 320))


def pictures():
    """Moving content with a dark part and a flipping band: plenty of coded blocks and plenty of skips."""
    rng = np.random.default_rng(11)
    base = rng.integers(0, 256, (H, W, 3)).astype(np.int16)
    base[:, : W // 3] //= 9
    out = []
    for i in range(FRAMES):
        a = np.roll(base, (i * 2, i * 5), (0, 1))
        a[(i * 7) % H:(i * 7) % H + 11] = 255 - a[(i * 7) % H:(i * 7) % H + 11]
        out.append(np.clip(a + rng.integers(-3, 4, a.shape), 0, 255).astype(np.uint8).tobytes())
    return out


def encode(force_python, qp):
    was = (cavlc_fast._tried, cavlc_fast._lib)
    try:
        if force_python:
            cavlc_fast._tried, cavlc_fast._lib = True, None
        else:
            cavlc_fast._tried, cavlc_fast._lib = False, None
            if not cavlc_fast.available():
                return None
        enc = TransformEncoder(W, H, 10, keyframe_interval=100, qp=qp, regions=REGIONS)
        frames = [enc.encode_frame(p)[0] for p in pictures()]
        return frames, dict(enc.stats), list(enc.region_bits)
    finally:
        cavlc_fast._tried, cavlc_fast._lib = was


class Tables(unittest.TestCase):
    def test_the_generated_header_is_up_to_date(self):
        """The C tables are generated from cavlc_tables.py, so the file on disk must match them."""
        if not HEADER.is_file():
            self.skipTest("the header has not been generated")
        self.assertEqual(HEADER.read_text(encoding="utf-8"), header_text(),
                         "cavlc_tables_generated.h is stale: run python3 -m pawne_engine.mp4.build_cavlc_fast")

    def test_the_cbp_map_in_the_header_inverts_the_python_one(self):
        text = header_text()
        line = next(l for l in text.splitlines() if l.startswith("static const unsigned int CBP_TO_CODE"))
        values = [int(v) for v in line.split("{")[1].split("}")[0].split(",")]
        for code, cbp in enumerate(T.GOLOMB_TO_INTER_CBP):
            self.assertEqual(values[cbp], code)


class SameBits(unittest.TestCase):
    def setUp(self):
        if not cavlc_fast.LIBRARY.is_file():
            self.skipTest("the C writer is not built (python3 -m pawne_engine.mp4.build_cavlc_fast)")

    def test_identical_at_several_quantizers(self):
        for qp in (20, 28, 34, 44):
            with self.subTest(qp=qp):
                py = encode(True, qp)
                c = encode(False, qp)
                self.assertIsNotNone(c, "the C library would not load")
                self.assertEqual(len(py[0]), len(c[0]))
                for i, (a, b) in enumerate(zip(py[0], c[0])):
                    self.assertEqual(a, b, "frame %d differs at quantizer %d" % (i, qp))
                self.assertEqual(py[1], c[1], "the readouts differ")
                self.assertEqual(py[2], c[2], "the bits counted per region differ")

    def test_a_coefficient_too_large_is_refused_not_silently_wrong(self):
        """The Python raises on a level past Baseline CAVLC; the C returns a reason instead of bad bits."""
        self.assertIn(-1, cavlc_fast.REASONS)
        self.assertIn("too large", cavlc_fast.REASONS[-1])


if __name__ == "__main__":
    unittest.main()
