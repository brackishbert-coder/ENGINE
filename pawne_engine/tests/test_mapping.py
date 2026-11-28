# HIGH-LEVEL, OUT-OF-SYSTEM WORK
import unittest
import numpy as np
from pawne_engine.mapping import MapWorld, Mover, Source, hear, listen_along

SR = 48000


def burst(seconds=0.5, at=0.0):
    x = np.zeros(int(SR * seconds)); n = 480
    x[int(at * SR):int(at * SR) + n] = np.random.default_rng(1).standard_normal(n) * 0.5
    return x


def standing(x, y):
    return lambda t: np.array([[x], [y]]).repeat(np.size(t), 1)


def world(src_at, wall=None):
    w = MapWorld(); w.add_place("a", 0, 0)
    if wall: w.add_wall(*wall)
    w.add_source(Source("s", burst(), at=src_at)); return w


class Mapping(unittest.TestCase):
    def test_double_the_distance_halves_the_level(self):
        near, _ = hear(world((10, 0)), standing(0, 0), 1.0)
        far, _ = hear(world((20, 0)), standing(0, 0), 1.0)
        r = np.abs(near).max() / np.abs(far).max()
        self.assertAlmostEqual(r, 2.0, delta=0.5)

    def test_far_sounds_arrive_late_by_distance_over_speed(self):
        out, _ = hear(world((34.3, 0)), standing(0, 0), 1.0)
        first = int(np.argmax(np.abs(out).max(0) > 1e-4))
        self.assertAlmostEqual(first / SR, 0.1, delta=0.01)

    def test_a_wall_in_between_makes_it_quieter_and_duller(self):
        open_, _ = hear(world((20, 0)), standing(0, 0), 1.0)
        walled, _ = hear(world((20, 0), (10, -5, 10, 5, 0.9)), standing(0, 0), 1.0)
        self.assertLess(np.abs(walled).max(), 0.5 * np.abs(open_).max())
        hf = lambda x: float(np.abs(np.diff(x[0])).sum() / (np.abs(x[0]).sum() + 1e-12))
        self.assertLess(hf(walled), hf(open_))
        around, _ = hear(world((20, 0), (10, 8, 10, 20, 0.9)), standing(0, 0), 1.0)
        self.assertAlmostEqual(float(np.abs(around).max()), float(np.abs(open_).max()), delta=1e-6)

    def test_left_and_right_follow_the_way_the_listener_faces(self):
        w = world((0, 10))                                    # source is north
        path = lambda t: np.stack([np.asarray(t) * 2.0, np.zeros(np.size(t))])      # walking east: north is on the left
        out, _ = hear(w, path, 0.5)
        self.assertGreater(float(np.abs(out[0]).sum()), 2 * float(np.abs(out[1]).sum()))

    def test_a_moving_source_changes_pitch(self):
        w = MapWorld(); w.add_place("far", 200, 0); w.add_place("here", 0, 0)
        w.add_mover(Mover("m", ["far", "here"], speed=40))
        t = np.arange(SR * 3) / SR
        w.add_source(Source("tone", np.sin(2 * np.pi * 500 * t), mover="m"))
        out, _ = hear(w, standing(0, 0), 3.0)
        seg = out[0, SR // 2: SR]                              # coming closer: higher than 500 hertz
        zc = np.sum(np.diff(np.sign(seg)) != 0) / 2 / (len(seg) / SR)
        self.assertGreater(zc, 515)

    def test_bad_maps_are_refused(self):
        w = MapWorld(); w.add_place("a", 0, 0)
        with self.assertRaises(ValueError): w.add_place("a", 1, 1)
        with self.assertRaises(ValueError): w.add_road("a", "nowhere")
        with self.assertRaises(ValueError): w.add_source(Source("s", burst(), mover="ghost"))
        with self.assertRaises(ValueError): w.add_source(Source("s", burst()))

    def test_walking_a_route_is_deterministic(self):
        def go():
            w = MapWorld(); w.add_place("a", 0, 0).add_place("b", 30, 0); w.add_source(Source("s", burst(1.0), at="b"))
            return listen_along(w, ["a", "b"], speed=10, seconds=3)[0]
        self.assertTrue(np.array_equal(go(), go()))


if __name__ == "__main__":
    unittest.main()
