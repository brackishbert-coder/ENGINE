# HIGH-LEVEL, OUT-OF-SYSTEM WORK
import unittest
import numpy as np
from pawne_engine.speech import say, say_phonemes, Voice, text_to_phonemes
from pawne_engine.speech.phonemes import VOWELS, number_words


class SpeechTests(unittest.TestCase):
    def test_same_text_same_samples(self):
        a, _ = say("The old clock is open."); b, _ = say("The old clock is open.")
        self.assertTrue(np.array_equal(a, b))

    def test_not_clipped_and_not_silent(self):
        x, sr = say("Hello, world.")
        self.assertLessEqual(float(np.abs(x).max()), 0.71); self.assertGreater(float(np.abs(x).max()), 0.5)
        self.assertGreater(len(x) / sr, 0.5)

    def test_faster_rate_is_shorter(self):
        slow, _ = say("Good day to you.", Voice(rate=0.8)); fast, _ = say("Good day to you.", Voice(rate=1.4))
        self.assertGreater(len(slow), len(fast))

    def test_voices_differ(self):
        a, _ = say("Hello there.", Voice(f0=90)); b, _ = say("Hello there.", Voice(f0=200, tract=0.8))
        self.assertFalse(len(a) == len(b) and np.array_equal(a, b))

    def test_vowel_formants_land_on_their_targets(self):
        sr = 22050
        for v in ("IY", "AE", "IH"):
            x, _ = say_phonemes([v, v, v], Voice(jitter=0)); mid = x[int(.1 * sr):int(.28 * sr)]
            S = np.abs(np.fft.rfft(mid * np.hanning(len(mid)))); fr = np.fft.rfftfreq(len(mid), 1 / sr)
            env = np.convolve(S, np.ones(int(150 / (fr[1] - fr[0]))) / int(150 / (fr[1] - fr[0])), "same")
            t2 = VOWELS[v][0][1]; m = (fr > t2 - 400) & (fr < t2 + 400)
            self.assertLess(abs(fr[m][np.argmax(env[m])] - t2), 120, v)

    def test_numbers_and_rules(self):
        self.assertEqual(number_words(342), ["three", "hundred", "forty", "two"])
        self.assertIn("?", text_to_phonemes("Is it open?"))
        self.assertEqual(text_to_phonemes("make")[:3], ["M", "EY", "K"])
        self.assertEqual(text_to_phonemes("chip")[0], "CH")

    def test_empty_text_gives_short_silence(self):
        x, sr = say("")
        self.assertTrue(len(x) > 0 and float(np.abs(x).max()) == 0.0)


if __name__ == "__main__":
    unittest.main()
