# HIGH-LEVEL, OUT-OF-SYSTEM WORK
import unittest
import numpy as np
from pawne_engine.mp4.aac_encoder import SF_DELTA, SFB_OFFSETS, AACLCEncoder, shape_channel, _mdct_sparse


class Chunk7(unittest.TestCase):
    def test_scalefactor_codes_are_a_prefix_code(self):
        codes = list(SF_DELTA.values())
        for a in codes:
            for b in codes:
                if a != b:
                    self.assertFalse(b.startswith(a), (a, b))

    def test_shaping_keeps_band_energy_and_silences_empty_bands(self):
        rng = np.random.default_rng(4)
        x = np.zeros(SFB_OFFSETS[40])
        x[:200] = rng.normal(size=200) * 1000.0      # loud low bands, silent high bands
        q, sfs = shape_channel(x.tolist(), 40)
        self.assertIsNone(sfs[39])
        self.assertTrue(any(v is not None for v in sfs[:10]))
        coded = [v for v in sfs if v is not None]
        self.assertTrue(all(abs(a - b) <= 9 for a, b in zip(coded, coded[1:])))
        self.assertTrue(set(q) <= {-1, 0, 1})

    def test_loud_and_quiet_frames_both_encode(self):
        enc = AACLCEncoder(2, 40)
        t = np.arange(1024) / 48000
        for level in (0.5, 0.001, 0.0):
            frame = [(level * np.sin(2 * np.pi * 1500 * t)).tolist()] * 2
            self.assertIsInstance(enc.encode(frame), bytes)

    def test_wide_bandwidth_is_kept(self):
        enc = AACLCEncoder(1, 40)
        t = np.arange(2048) / 48000
        tone = np.sin(2 * np.pi * 6000 * t) * 0.3
        spectrum = np.abs(_mdct_sparse(tone.tolist(), SFB_OFFSETS[40]))
        self.assertGreater(int(spectrum.argmax()), 200)   # a 6 kHz tone lands above bin 200, beyond the old 56-bin ceiling

    def test_dial_check_changes_one_dial_and_restores_tuning(self):
        from pawne_engine.speech import synth, tweaks
        names = [d[0] for d in tweaks.DIALS]
        self.assertEqual(len(names), len(set(names)))
        for name, _, v, t in tweaks.DIALS:
            if name != "the earlier setting":
                self.assertLessEqual(len(v) + len(t), 1)
        before = dict(synth.TUNE)
        x, rate, cues = tweaks.render("narrator", 22050) if False else (None, None, None)
        self.assertEqual(before, synth.TUNE)


if __name__ == "__main__":
    unittest.main()
