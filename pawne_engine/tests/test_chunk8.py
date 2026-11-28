# HIGH-LEVEL, OUT-OF-SYSTEM WORK
import unittest
import numpy as np
from pawne_engine.music import Score, Track, Note, compose, render, levels, notes_from_counts, cut_on_beats, arrange, scale_pitches, SCALES
from pawne_engine.music.instruments import INSTRUMENTS
from pawne_engine.music.player import _voice, RATE


def peak_hz(x, sr=RATE):
    spec = np.abs(np.fft.rfft(x * np.hanning(len(x))))
    return np.argmax(spec) * sr / len(x)


class Chunk8(unittest.TestCase):
    def test_tempo_map_counts_through_changes(self):
        s = Score(tempo=120.0, tempo_changes=[(4, 60.0)])
        self.assertAlmostEqual(s.seconds_at(4), 2.0)          # four beats at 120
        self.assertAlmostEqual(s.seconds_at(6), 4.0)          # two more at 60
        self.assertAlmostEqual(s.seconds_at(2), 1.0)

    def test_pitched_voices_play_the_right_pitch(self):
        for name in ("keys", "bass", "lead", "pad", "pluck"):
            x = _voice(name, 69, 0.8, 0.8, RATE)[: RATE // 2]     # A above middle C
            self.assertAlmostEqual(peak_hz(x), 440.0, delta=3.0, msg=name)

    def test_every_voice_is_finite_quiet_enough_and_repeatable(self):
        for name in INSTRUMENTS:
            pitches = (36, 38, 39, 42, 46, 45, 70) if name == "drums" else (48, 69)
            for p in pitches:
                a, b = _voice(name, p, 0.4, 0.9, RATE), _voice(name, p, 0.4, 0.9, RATE)
                self.assertTrue(np.all(np.isfinite(a)))
                self.assertLessEqual(float(np.abs(a).max()), 1.3, (name, p))
                self.assertGreater(float(np.abs(a).max()), 0.02, (name, p))
                self.assertTrue(np.array_equal(a, b), (name, p))

    def test_voices_end_without_a_click(self):
        for name in INSTRUMENTS:
            x = _voice(name, 40 if name == "drums" else 60, 0.5, 0.9, RATE)
            self.assertLess(abs(float(x[-1])), 1e-3, name)

    def test_render_shape_ceiling_and_pan(self):
        s = Score(tempo=120)
        s.track("l", "keys", 1.0, -1.0).add(0, 1, 60, 1.0)
        for i in range(30):
            s.tracks[0].add(0, 1, 60 + (i % 5), 1.0)           # many loud notes at once
        pcm = render(s)
        self.assertEqual(pcm.shape[0], 2)
        self.assertLessEqual(float(np.abs(pcm).max()), 0.92 + 1e-9)
        self.assertLess(float(np.abs(pcm[1]).max()), 1e-6)     # hard left leaves the right silent
        self.assertGreaterEqual(pcm.shape[1], int(s.duration() * RATE))

    def test_quiet_mix_is_not_boosted(self):
        s = Score(); s.track("a", "keys", 0.1).add(0, 1, 60, 0.2)
        self.assertLess(float(np.abs(render(s)).max()), 0.2)

    def test_compose_is_deterministic_and_seeds_differ(self):
        a, b, c = compose(3, 8), compose(3, 8), compose(4, 8)
        key = lambda sc: [(t.name, n.start, n.pitch) for t in sc.tracks for n in t.notes]
        self.assertEqual(key(a), key(b))
        self.assertNotEqual(key(a), key(c))

    def test_melody_stays_in_the_scale(self):
        sc = compose(5, 16, root=57, scale="dorian")
        lead = next(t for t in sc.tracks if t.name == "lead")
        self.assertTrue(lead.notes)
        for n in lead.notes:
            self.assertIn((int(n.pitch) - 57) % 12, SCALES["dorian"])

    def test_counts_become_notes(self):
        sc = notes_from_counts([0, 1, 3, 0, 8], scale="pentatonic", step_beats=1.0)
        notes = sc.tracks[0].notes
        self.assertEqual([n.start for n in notes], [1.0, 2.0, 4.0])
        self.assertLess(notes[0].velocity, notes[2].velocity)          # more births, louder
        for n in notes:
            self.assertIn((int(n.pitch) - 57) % 12, SCALES["pentatonic"])

    def test_slice_shift_join_keep_the_notes(self):
        s = Score(); s.track("a", "keys").add(0, 1, 60).add(4, 1, 62).add(9, 1, 64)
        part = s.slice(4, 8)
        self.assertEqual([n.start for n in part.tracks[0].notes], [0.0])
        both = s.joined(s, at=20)
        self.assertEqual(len(both.tracks[0].notes), 6)
        self.assertEqual(s.shifted(3).tracks[0].notes[0].start, 3.0)

    def test_cut_and_arrange_lengths(self):
        pcm = np.random.default_rng(1).normal(size=(2, RATE * 10)) * 0.1
        beats = [i * 500.0 for i in range(1, 20)]                      # a beat every half second
        pieces = cut_on_beats(pcm, beats, per_slice=4)
        self.assertEqual(sum(p.shape[1] for p in pieces), pcm.shape[1])
        out = arrange(pieces, [2, 0, 1], crossfade_ms=10)
        want = sum(pieces[i].shape[1] for i in (2, 0, 1)) - 2 * int(RATE * 0.010)
        self.assertEqual(out.shape[1], want)
        back = arrange(pieces, [0], reverse=(0,))
        self.assertTrue(np.array_equal(back, pieces[0][:, ::-1]))

    def test_scale_pitches(self):
        ps = scale_pitches(60, "major", 60, 72)
        self.assertEqual(ps, [60, 62, 64, 65, 67, 69, 71, 72])


if __name__ == "__main__":
    unittest.main()
