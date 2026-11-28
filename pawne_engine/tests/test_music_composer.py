# HIGH-LEVEL, OUT-OF-SYSTEM WORK
import unittest
import numpy as np
from pawne_engine.music import Score, compose, compose_from_structure, render, SCALES
from pawne_engine.music.effects import room_response, echo

GRAPH = {"nodes": [
    {"id": "n0", "kind": "place", "colour": "purple", "box": [10, 10, 110, 60]},
    {"id": "n1", "kind": "place", "colour": "blue", "box": [300, 20, 380, 90]},
    {"id": "n2", "kind": "writing", "colour": "black", "box": [20, 300, 120, 330]},
    {"id": "n3", "kind": "place", "colour": "yellow", "box": [320, 280, 390, 350]}],
    "edges": [{"from": "n0", "to": "n1"}, {"from": "n1", "to": "n3"}, {"from": "n3", "to": "n2"}]}


class MusicComposer(unittest.TestCase):
    def test_room_tail_fades_and_ears_differ(self):
        l, r = room_response(1.0, 48000)
        self.assertAlmostEqual(float(np.sum(l ** 2)), 1.0, places=3)
        self.assertFalse(np.allclose(l, r))
        early, late = np.sum(l[:12000] ** 2), np.sum(l[-12000:] ** 2)
        self.assertGreater(early, 50 * late)

    def test_echo_is_late_and_fading(self):
        x = np.zeros((2, 4800)); x[:, 0] = 1.0
        e = echo(x, 48000, 0.1, taps=3, feedback=0.5)
        self.assertEqual(float(np.abs(e[:, :4800]).max()), 0.0)                 # nothing before the first repeat
        self.assertGreater(abs(e[:, 4800]).max(), abs(e[:, 9600]).max())

    def test_room_send_makes_a_tail_and_dry_has_none(self):
        wet = Score(tempo=100); wet.track("k", "keys", 0.8, 0.0, reverb=0.6).add(0, 1, 60)
        dry = Score(tempo=100); dry.track("k", "keys", 0.8).add(0, 1, 60)
        a, b = render(wet), render(dry)
        i = int(1.2 * 48000)
        self.assertGreater(float(np.abs(a[:, i:i + 14400]).max()), 0.005)
        self.assertEqual(float(np.abs(b[:, i:i + 14400]).max()), 0.0)
        self.assertGreater(a.shape[1], b.shape[1])

    def test_sends_survive_slice_shift_and_join(self):
        s = Score(); s.track("a", "keys", 0.8, 0.0, reverb=0.4, echo=0.2).add(0, 1, 60)
        for t in (s.slice(0, 4), s.shifted(2), s.joined(s)):
            self.assertEqual((t.tracks[0].reverb, t.tracks[0].echo), (0.4, 0.2))

    def test_walk_is_deterministic_and_seeds_differ(self):
        key = lambda sc: [(t.name, n.start, n.pitch) for t in sc.tracks for n in t.notes]
        self.assertEqual(key(compose_from_structure(GRAPH, 5, 24)), key(compose_from_structure(GRAPH, 5, 24)))
        self.assertNotEqual(key(compose_from_structure(GRAPH, 5, 24)), key(compose_from_structure(GRAPH, 6, 24)))

    def test_walk_follows_the_page(self):
        sc = compose_from_structure(GRAPH, 2, 40, under=False)
        voices = {t.instrument for t in sc.tracks}
        self.assertTrue(voices <= {"pad", "bell", "pluck", "keys"})              # purple, blue, yellow, writing
        pans = {t.pan for t in sc.tracks}
        self.assertTrue(min(pans) < 0 < max(pans))                              # left and right of the page are heard apart
        notes = [n for t in sc.tracks for n in t.notes]
        for n in notes:
            self.assertIn((int(n.pitch) - 57) % 12, SCALES["minor"])
        high = [n.pitch for t in sc.tracks if t.instrument == "bell" for n in t.notes]   # n1 is near the top of the page
        low = [n.pitch for t in sc.tracks if t.instrument == "pluck" for n in t.notes]    # writing and n3 sit low
        self.assertGreater(np.mean(high), np.mean(low))

    def test_busier_drawings_go_faster(self):
        slow = {"nodes": GRAPH["nodes"], "edges": GRAPH["edges"][:1]}
        self.assertLess(compose_from_structure(slow, 1, 8).tempo, compose_from_structure(GRAPH, 1, 8).tempo + 1e-9)

    def test_empty_structure_is_refused(self):
        with self.assertRaises(ValueError):
            compose_from_structure({"nodes": [], "edges": []})

    def test_composed_piece_renders_within_ceiling(self):
        pcm = render(compose(3, 4))
        self.assertLessEqual(float(np.abs(pcm).max()), 0.92 + 1e-9)


if __name__ == "__main__":
    unittest.main()
