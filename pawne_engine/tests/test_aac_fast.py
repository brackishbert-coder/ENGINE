# HIGH-LEVEL, OUT-OF-SYSTEM WORK
"""The C scale factor path must choose exactly what the engine's own numpy chooses."""
import unittest

import numpy as np

from pawne_engine.mp4 import aac_fast
from pawne_engine.mp4.aac_encoder import AACLCEncoder, SF_BITS, SF_DELTA


def numpy_path(cost, deltas, pens):
    """The reference: the path as aac_encoder worked it out before the C was written."""
    cost = np.asarray(cost, float)
    ncands = cost.shape[1]
    best = cost[0].copy(); back = []
    for r in range(1, cost.shape[0]):
        new = np.full(ncands, 1e18); arg = np.zeros(ncands, int)
        for d, pen in zip(deltas, pens):
            if d >= 0:
                cand = best[:ncands - d] + pen if d else best + pen
                idx = np.arange(d, ncands) if d else np.arange(ncands)
                src = np.arange(ncands - d)
            else:
                cand = best[-d:] + pen; idx = np.arange(ncands + d); src = np.arange(-d, ncands)
            better = cand < new[idx]
            new[idx[better]] = cand[better]; arg[idx[better]] = src[better]
        best = new + cost[r]; back.append(arg)
    k = int(best.argmin()); path = [k]
    for arg in reversed(back):
        k = int(arg[k]); path.append(k)
    path.reverse()
    return path


class ThePath(unittest.TestCase):
    def setUp(self):
        if not aac_fast.LIBRARY.is_file():
            self.skipTest("the C path is not built (python3 -m pawne_engine.mp4.build_aac_fast)")
        aac_fast._tried, aac_fast._lib = False, None
        if not aac_fast.available():
            self.skipTest("the C path would not load")

    def test_matches_the_numpy_path_on_many_shapes(self):
        deltas = sorted(SF_DELTA)
        pens = [0.35 * SF_BITS[d] for d in deltas]
        rng = np.random.default_rng(4)
        # Candidate counts the encoder can actually produce: shape_channel returns early below
        # peak_e 1e-18, and at that floor there are already 49 candidates (see the test below), so the
        # count is never smaller than the largest scale factor step.
        for bands, cands in ((1, 49), (1, 65), (2, 49), (5, 56), (40, 65), (49, 49)):
            with self.subTest(bands=bands, cands=cands):
                cost = rng.random((bands, cands)) * 40
                cost[rng.random((bands, cands)) < 0.25] = 1e9          # bands with candidates that code nothing
                self.assertEqual(aac_fast.sf_path(cost, deltas, pens), numpy_path(cost, deltas, pens))

    def test_the_candidate_count_never_drops_below_the_largest_step(self):
        """Why the shapes above start at 49.

        The numpy path slices with best[:ncands - d], and when d is larger than ncands that negative end
        gives a non-empty slice while its index array is empty, which raises. The C has no such case: it
        walks sources and keeps those whose target lands inside. It cannot be reached through the encoder,
        and this test says why: shape_channel gives up below peak energy 1e-18, and there the candidate
        list is already 49 long, while the largest step the standard codes is 9."""
        from pawne_engine.mp4.aac_encoder import STEP_OFFSET
        peak_e = 1e-18
        top = int(round(STEP_OFFSET + 4 * np.log2(max(float(np.sqrt(peak_e)), 1e-12)) + 4))
        candidates = min(255, top) + 1 - max(0, top - 64)
        self.assertEqual(candidates, 49)
        self.assertGreater(candidates, max(abs(d) for d in SF_DELTA))

    def test_ties_are_broken_the_same_way(self):
        """Equal costs everywhere: both must keep the first delta that reaches a candidate, and the first smallest."""
        deltas = sorted(SF_DELTA)
        pens = [0.0] * len(deltas)                                      # every move free, so everything ties
        cost = np.zeros((6, 11))
        self.assertEqual(aac_fast.sf_path(cost, deltas, pens), numpy_path(cost, deltas, pens))

    def test_the_whole_encoder_gives_the_same_bytes_either_way(self):
        rng = np.random.default_rng(9)
        t = np.arange(1024 * 8) / 48000.0
        tone = 0.3 * np.sin(2 * np.pi * 440 * t) + 0.1 * np.sin(2 * np.pi * 2630 * t)
        noisy = tone + 0.02 * rng.standard_normal(t.size)
        blocks = [[noisy[i * 1024:(i + 1) * 1024].tolist(),
                   (0.6 * noisy)[i * 1024:(i + 1) * 1024].tolist()] for i in range(8)]

        was = (aac_fast._tried, aac_fast._lib)
        try:
            aac_fast._tried, aac_fast._lib = True, None               # pretend it is not there
            py = [AACLCEncoder(2, 40).encode(b) for b in blocks]
            aac_fast._tried, aac_fast._lib = False, None
            c = [AACLCEncoder(2, 40).encode(b) for b in blocks]
        finally:
            aac_fast._tried, aac_fast._lib = was
        self.assertEqual(py, c)

    def test_bad_shapes_are_refused(self):
        with self.assertRaises(RuntimeError):
            aac_fast.sf_path(np.zeros((0, 4)), [0], [0.0])


if __name__ == "__main__":
    unittest.main()
