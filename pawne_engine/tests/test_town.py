# HIGH-LEVEL, OUT-OF-SYSTEM WORK
import math
import unittest
import numpy as np
from pawne_engine.town import load_town, simulate, mix_audio, FrameRenderer, Town
from pawne_engine.town.dialogue import converse


class TownTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.town = load_town()
        cls.sim = simulate(cls.town, seed=314, seconds=100, speak=False)

    def test_every_place_reachable_from_every_other(self):
        doors = sorted({p["door"] for p in self.town.places})
        for b in doors: self.assertTrue(self.town.path(doors[0], b))

    def test_path_is_continuous_along_roads(self):
        pts = self.town.path(self.town.places[0]["door"], self.town.places[5]["door"])
        for (x0, y0), (x1, y1) in zip(pts, pts[1:]): self.assertGreater(math.hypot(x1 - x0, y1 - y0), 0)

    def test_same_seed_same_run_and_other_seed_differs(self):
        again = simulate(self.town, seed=314, seconds=100, speak=False)
        self.assertEqual(self.sim.fingerprint(), again.fingerprint())
        self.assertNotEqual(self.sim.fingerprint(), simulate(self.town, seed=2, seconds=100, speak=False).fingerprint())

    def test_walkers_stay_on_the_map(self):
        self.assertTrue((self.sim.pos[..., 0] >= 0).all() and (self.sim.pos[..., 0] <= self.town.width).all())
        self.assertTrue((self.sim.pos[..., 1] >= 0).all() and (self.sim.pos[..., 1] <= self.town.height).all())

    def test_talkers_stand_still_while_talking(self):
        c = self.sim.conversations[0]; i, j = c["pair"]
        a, b = int(c["start"] * self.sim.fps) + 1, int(c["end"] * self.sim.fps) - 1
        self.assertLess(float(np.ptp(self.sim.pos[i, a:b, 0])), 1e-3)
        self.assertTrue((self.sim.state[i, a:b] == 2).all() and (self.sim.state[j, a:b] == 2).all())

    def test_there_are_conversations_and_lines_do_not_overlap(self):
        self.assertGreater(len(self.sim.conversations), 0)
        for c in self.sim.conversations:
            ts = [(l["t"], l["t"] + l["dur"]) for l in c["lines"]]
            for (a0, a1), (b0, b1) in zip(ts, ts[1:]): self.assertLessEqual(a1, b0 + 1e-9)

    def test_an_item_changes_hands_only_when_the_giver_has_it(self):
        for c in self.sim.conversations:
            if c["transfer"]:
                g, k = c["transfer"]; f = int(c["start"] * self.sim.fps)
                self.assertGreaterEqual(self.sim.carry[g, f], 0); self.assertEqual(self.sim.carry[k, f], -1)

    def test_items_remain_at_dropoff_places_until_picked_up(self):
        self.assertTrue(any(e["event"] == "item dropped" for e in self.sim.item_events))
        self.assertTrue(any(e["event"] == "item picked up" for e in self.sim.item_events))
        for e in self.sim.item_events:
            f, p, item = e["frame"], e["place"], e["item"]
            if e["event"] == "item dropped":
                self.assertEqual(int(self.sim.placed[p, f]), item)
            else:
                self.assertEqual(int(self.sim.placed[p, f]), -1)

    def test_dropoff_items_are_present_in_rendered_frames(self):
        event = next(e for e in self.sim.item_events if e["event"] == "item dropped")
        renderer = FrameRenderer(self.town, self.sim, size=(240, 160))
        shown = {(place, item) for place, item, _, _ in renderer.placed_items(event["frame"])}
        self.assertIn((event["place"], event["item"]), shown)

    def test_pickup_and_dropoff_never_create_or_lose_an_item(self):
        totals = [int((self.sim.carry[:, f] >= 0).sum() + (self.sim.placed[:, f] >= 0).sum())
                  for f in range(self.sim.carry.shape[1])]
        self.assertTrue(totals)
        self.assertEqual(min(totals), max(totals))

    def test_no_repeated_line_in_one_conversation(self):
        import random
        for s in range(40):
            texts = [t for _, t, _ in converse(random.Random(s), self.town.places[0], ["a", "b"], None, False)]
            self.assertEqual(len(texts), len(set(texts)))

    def test_speech_run_has_audio_that_mixes_without_clipping(self):
        s = simulate(self.town, seed=7, seconds=60, speak=True)
        m = mix_audio(s); self.assertLessEqual(float(np.abs(m).max()), 0.95); self.assertGreater(float(np.abs(m).max()), 0.1)
        with self.assertRaises(ValueError): mix_audio(simulate(self.town, seed=7, seconds=60, speak=False))

    def test_frames_render_at_the_requested_size(self):
        r = FrameRenderer(self.town, self.sim, size=(240, 160)); im = r.frame(30)
        self.assertEqual(im.size, (240, 160))

    def test_bad_kind_and_too_few_walkers_are_refused(self):
        import copy
        spec = copy.deepcopy(self.town.spec); spec["places"][0]["kind"] = "castle"
        with self.assertRaises(ValueError): Town(spec)
        with self.assertRaises(ValueError): simulate(self.town, agents=self.sim and (simulate.__defaults__[0][0],), seconds=5, speak=False)


if __name__ == "__main__":
    unittest.main()
