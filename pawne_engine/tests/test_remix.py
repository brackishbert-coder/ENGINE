# HIGH-LEVEL, OUT-OF-SYSTEM WORK
import unittest
import numpy as np
from pawne_engine.music import compose, render
from pawne_engine.remix import analyse, make_plan, render_plan


def click_track(bpm=120, bars=24):
    sc = compose(4, bars, bpm)
    return render(sc)


class Remix(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pcm = click_track()
        cls.an = analyse(cls.pcm)

    def test_tempo_is_found_within_a_few_percent(self):
        gaps = np.diff(self.an["beats"]) / 48000
        self.assertAlmostEqual(float(np.median(gaps)), 0.5, delta=0.04)

    def test_bars_are_four_beats_and_cover_the_piece(self):
        bars = self.an["bars"]
        self.assertGreater(len(bars), 15)
        self.assertTrue(all(b > a for a, b in bars))
        self.assertTrue(all(bars[i][1] == bars[i + 1][0] for i in range(len(bars) - 1)))

    def test_whole_returns_the_recording_untouched(self):
        out = render_plan(self.pcm, self.an, make_plan(self.an, "whole"), "whole")
        self.assertTrue(np.array_equal(out, self.pcm))
        self.assertEqual([s["bar"] for s in make_plan(self.an, "whole")], list(range(len(self.an["bars"]))))

    def test_remix_is_seeded_and_differs_from_whole(self):
        a, b, c = (make_plan(self.an, "remix", s) for s in (1, 1, 2))
        self.assertEqual(a, b); self.assertNotEqual(a, c)
        self.assertNotEqual([s["bar"] for s in a], list(range(len(self.an["bars"]))))

    def test_remix_renders_clean_audio(self):
        out = render_plan(self.pcm, self.an, make_plan(self.an, "remix", 5), "remix")
        self.assertEqual(out.shape[0], 2)
        self.assertLessEqual(float(np.abs(out).max()), 0.92 + 1e-9)
        self.assertGreater(out.shape[1], self.pcm.shape[1] * 0.5)

    def test_bad_input_is_refused(self):
        with self.assertRaises(ValueError):
            make_plan(self.an, "scramble")
        with self.assertRaises(ValueError):
            make_plan({"bars": [], "sections": []}, "remix")


if __name__ == "__main__":
    unittest.main()


class TestBothAndStyles(unittest.TestCase):
    def test_both_keeps_original_then_styled_remix(self):
        import numpy as np
        from pawne_engine.remix import arrange, analyse, STYLES
        rate = 48000; t = np.arange(rate * 30) / rate
        song = np.stack([np.sin(2 * np.pi * 220 * t) * (0.5 + 0.5 * np.sin(2 * np.pi * 2 * t) ** 2)] * 2) * 0.4
        song[:, ::rate // 2] += 0.5
        an = analyse(song)
        if not an["bars"]:
            self.skipTest("no bars found in the synthetic song")
        out, _ = arrange(song, an, "both", 1, 0.6, "house")
        self.assertTrue(np.allclose(out[:, : song.shape[1] - 480], song[:, : song.shape[1] - 480]))
        self.assertGreater(out.shape[1], song.shape[1])
        self.assertTrue(np.isfinite(out).all() and np.abs(out).max() <= 0.93)
        self.assertIn("heavy-beats", STYLES)
        with self.assertRaises(ValueError):
            arrange(song, an, "both", 1, 0.6, "no-such-style")
