# HIGH-LEVEL, OUT-OF-SYSTEM WORK
"""Tests of the queue government's rules on a small made-up town (numbers refer to the specification's requirements)."""
import math, tempfile, types, unittest
from collections import deque
import numpy as np
from pawne_engine.characters.dynamics import Page
from pawne_engine.queues.world import World, TRASH
from pawne_engine.queues.grammar import Grammar


def town():
    names = ["City Hall", "Duck Pond", "Reza Pond", "Library"]
    T = types.SimpleNamespace(); T.NODES = [(0, 0), (100, 0), (200, 0), (300, 0)]
    T.PLACES = [{"name": n, "kind": "code", "x": 100 * i, "y": 0, "door": i, "dx": 100 * i, "dy": 0} for i, n in enumerate(names)]
    T.path = lambda a, b: [T.NODES[k] for k in (range(a, b + 1) if a <= b else range(a, b - 1, -1))]
    return T


def art():
    parts = [{"id": i, "char": i, "colour": (200, 40 * i, 90), "area": 100 + i, "ink": False} for i in range(4)]
    chars = [{"id": i, "main": (200, 40 * i, 90), "centroid": (50.0 + 30 * i, 60.0), "area": 100 + i, "parts": [i]} for i in range(4)]
    return {"size": (200, 120), "parts": parts, "characters": chars, "relations": [{"a": 0, "b": 1, "kind": "touch", "weight": 3.0}]}


def world(story="Reza Pond 🦒 ( 😴 ) universe++ Duck", seconds=5):
    f = tempfile.NamedTemporaryFile("w", suffix=".bnf", delete=False, encoding="utf-8"); f.write('<document> ::= <a>\n<a> ::= "( 🦒 )"\n'); f.close()
    a = art(); pg = Page(a, ({}, {}), 1, 5)
    return World(town(), story, f.name, [("art_1", a)], [pg], seconds, 5)


class TestStart(unittest.TestCase):
    def test_story_in_queues_art_at_places(self):                                       # D22
        W = world(); queued = [i for w in W.W for i in w.queue]
        self.assertEqual(sorted(queued), sorted(k for k, v in W.items.items() if v["kind"] == "object"))
        laid = [i for v in W.at_place.values() for i in v]
        self.assertTrue(laid and all(W.items[i]["kind"] == "art" for i in laid))
        self.assertTrue(all(w.carrying is None for w in W.W))


class TestExchange(unittest.TestCase):
    def setUp(self):
        self.W = world(); self.a, self.b = self.W.W[0], self.W.W[1]
        for w in self.W.W:
            w.queue.clear()

    def item(self, text, art=None, kind="object"):
        k = f"t{len(self.W.items)}"; self.W.items[k] = {"id": k, "text": text, "art": art, "kind": kind, "about": None}; return k

    def test_top_three_presented_rest_refuse_when_nothing_fits(self):                   # R14, R18, R19
        ids = [self.item(f"zz{k}") for k in range(5)]; self.b.queue.extend(ids)
        self.W.exchange(self.a, self.b, 0)
        self.assertEqual(list(self.b.queue), ids[3:]); self.assertEqual(sorted(r["item"] for r in self.W.refuse), sorted(ids[:3]))

    def test_trash_presents_all_and_never_drops(self):                                  # R14, R21
        t = self.W.W[TRASH]; ids = [self.item(f"zz{k}") for k in range(5)]; t.queue.extend(ids)
        self.W.exchange(self.a, t, 0)
        self.assertEqual(self.W.refuse, []); self.assertEqual(sorted(i for b in t.bodies for i in b.queue), sorted(ids))

    def test_best_answer_taken_to_bottom_others_refuse(self):                          # R15, R17, R20, D21
        self.W.GX.add({"id": "r", "kind": "touch", "produces": ["Reza Pond", "Reza", "Pond", "Duck"], "art": ["art_1:char0", "art_1:char1"]})
        good = self.item("Reza Pond", "art_1:char0"); worse = self.item("Duck", "art_1:char1"); bad = self.item("zz")
        self.a.queue.append("x0"); self.W.items["x0"] = {"id": "x0", "text": "q", "art": None, "kind": "object", "about": None}
        self.b.queue.extend([good, worse, bad]); self.W.exchange(self.a, self.b, 0)
        self.assertEqual(self.a.queue[-1], good); self.assertIn(bad, [r["item"] for r in self.W.refuse]); self.assertIn(worse, [r["item"] for r in self.W.refuse])

    def test_tie_takes_all(self):                                                        # R17
        self.W.GX.add({"id": "r", "kind": "touch", "produces": ["Pond", "Duck Pond"], "art": ["art_1:char0", "art_1:char1"]})
        x = self.item("Pond", "art_1:char0"); y = self.item("Pond", "art_1:char1"); self.b.queue.extend([x, y]); self.W.exchange(self.a, self.b, 0)
        self.assertIn(x, self.a.queue); self.assertIn(y, self.a.queue)

    def test_new_rule_is_taken_up_from_the_presenter(self):                             # R16, D16
        self.b.personal.add({"id": "rb", "kind": "touch", "produces": ["Reza Pond", "Reza", "Pond"], "art": ["art_1:char2"]})
        x = self.item("Reza Pond", "art_1:char2"); self.b.queue.append(x); self.W.exchange(self.a, self.b, 0)
        self.assertIn("rb", self.a.pending); self.assertIn(x, self.a.queue)

    def test_art_must_fit_too(self):                                                     # D18
        self.W.GX.add({"id": "r", "kind": "touch", "produces": ["Reza Pond"], "art": []})
        x = self.item("Reza Pond", "art_1:char3"); self.assertIsNone(self.W.fits(self.W.items[x], self.a))


class TestUncertaintyAndCityHall(unittest.TestCase):
    def test_four_parts_and_city_hall_clears_rules(self):                               # D9, D16, D15
        W = world(); w = W.W[0]; w.queue.clear(); W.items["z"] = {"id": "z", "text": "zz", "art": None, "kind": "object", "about": None}; w.queue.append("z")
        w.personal.add({"id": "r1", "kind": "touch", "produces": ["Q"], "art": []}); w.pending.add("r1")
        u = W.uncertainty(w); self.assertEqual((u["queue"], u["rules"]), (1, 1))
        w.bodies[0].goal = W.city_hall; W.arrive(w, w.bodies[0])
        self.assertEqual(W.uncertainty(w)["rules"], 0); self.assertIn("r1", [r["id"] for r in W.GX.extra])

    def test_more_uncertain_asks_first(self):                                            # D5
        W = world(); a, b = W.W[0], W.W[1]; b.pending.update({"p1", "p2", "p3"})
        W.meet(a, a.bodies[0], b, b.bodies[0]); m = [e for e in W.events if e["event"] == "meeting"][-1]
        self.assertEqual(m["first"], b.tag)


class TestTrashBodies(unittest.TestCase):
    def test_trash_routes_to_the_refuse_coordinate_not_just_a_building(self):
        W = world(); trash = W.W[TRASH]; body = trash.bodies[0]
        body.node = 0; body.x, body.y = W.T.NODES[0]
        W.refuse[:] = [{"item": "lost", "x": 145.0, "y": 12.0}]
        W.items["lost"] = {"id": "lost", "text": "lost", "art": None, "kind": "object", "about": None}
        W.go_to_refuse(trash, body)
        self.assertEqual(body.route[-1], (145.0, 12.0))
        self.assertEqual(body.why, "refuse")

    def test_trash_collects_refuse_at_the_target_even_when_far_from_building_center(self):
        W = world(); trash = W.W[TRASH]; body = trash.bodies[0]
        W.refuse[:] = [{"item": "lost", "x": 145.0, "y": 12.0}]
        W.items["lost"] = {"id": "lost", "text": "lost", "art": None, "kind": "object", "about": None}
        body.x, body.y = 145.0, 12.0; body.goal = 1
        W.arrive(trash, body)
        self.assertFalse(W.refuse)
        self.assertIn("lost", body.queue)

    def test_trash_collects_refuse_while_walking_past_it(self):
        W = world(); trash = W.W[TRASH]; body = trash.bodies[0]
        W.refuse[:] = [{"item": "lost", "x": 50.0, "y": 10.0}]
        W.items["lost"] = {"id": "lost", "text": "lost", "art": None, "kind": "object", "about": None}
        body.state = "walk"; body.route = [(100.0, 0.0)]; body.goal = 1
        body.x, body.y = 0.0, 0.0
        W.step_body(trash, body, 1.0, 100.0)
        self.assertFalse(W.refuse)
        self.assertIn("lost", body.queue)
        self.assertTrue(any(e["event"] == "refuse picked up" and e["item"] == "lost" for e in W.events))

    def test_split_up_to_four_then_force_on_top(self):                                   # R27, R28, R30, C2
        W = world(); t = W.W[TRASH]; W.trash_base = 2
        for k in range(40):
            W.items[f"j{k}"] = {"id": f"j{k}", "text": "zz", "art": None, "kind": "object", "about": None}
        t.bodies[0].queue = deque(f"j{k}" for k in range(5)); W.check_split(t)
        self.assertEqual(len(t.bodies), 2); self.assertEqual(list(t.bodies[0].queue), ["j0", "j1"])
        for k in range(5, 40):
            t.bodies[-1].queue.append(f"j{k}"); W.check_split(t)
        self.assertEqual(len(t.bodies), 4)
        over = next(b for b in t.bodies if getattr(b, "overfull", False)); other = W.W[0]; top = over.queue[0]
        W.force(over, other); self.assertEqual(other.queue[0], top)


class TestTokens(unittest.TestCase):
    def test_token_set_down_where_it_belongs(self):                                      # R22, D4
        W = world(); w = W.W[0]; W.GX.add({"id": "r", "kind": "touch", "produces": ["Reza", "Reza Pond"], "art": ["art_1:char0"]})
        W.items["k"] = {"id": "k", "text": "Reza", "art": "art_1:char0", "kind": "art", "about": None}; w.carrying = "k"
        W.at_place[2] = []; w.queue.append("master-key"); w.bodies[0].goal = 2; W.arrive(w, w.bodies[0]); self.assertEqual(W.tokens.get("k"), 2); self.assertIsNone(w.carrying)

    def test_ambiguous_carried_item_is_left_at_a_later_visited_building(self):
        W = world(); w = W.W[0]
        W.GX.add({"id": "r", "kind": "touch", "produces": [], "art": ["art_1:char0"]})
        W.items["k"] = {"id": "k", "text": "", "art": "art_1:char0", "kind": "art", "about": None}
        w.carrying = "k"; w.carrying_from = 0; w.bodies[0].goal = 1
        W.arrive(w, w.bodies[0])
        self.assertNotEqual(w.carrying, "k")
        self.assertEqual(W.tokens.get("k"), 1)
        event = [e for e in W.events if e["event"] == "token placed"][-1]
        self.assertEqual((event["believed"], event["actual"]), ("dropoff", "outside"))


class TestRun(unittest.TestCase):
    def test_short_run_records(self):                                                     # R37, R39 to R46
        W = world(seconds=8); W.run(); out = W.export()
        self.assertIn("events", out); self.assertTrue(out["readouts"]); self.assertIn("trash_grammar", out)
        r = out["readouts"][-1]; self.assertEqual(set(r["workers"]), {"#io+", "#io-", "#ONE", "#ZRO", "#TRASH"})
        self.assertTrue(all(v["document_derives"] for v in r["workers"].values()))


class TestDoors(unittest.TestCase):
    def test_door_shut_without_a_key(self):                                              # D29
        W = world(); w = W.W[0]; W.GX.add({"id": "r", "kind": "touch", "produces": ["Reza", "Reza Pond"], "art": ["art_1:char0"]})
        W.items["k"] = {"id": "k", "text": "Reza", "art": "art_1:char0", "kind": "art", "about": None, "ckind": "character"}; w.carrying = "k"
        W.at_place[2] = []; W.master_at = 0; w.bodies[0].goal = 2; W.arrive(w, w.bodies[0])
        self.assertEqual(w.carrying, "k"); self.assertTrue(any(e["event"] == "door shut" for e in W.events))

    def test_master_key_found_where_it_lies(self):                                       # D30
        W = world(); w = W.W[0]; W.master_at = 3; w.bodies[0].goal = 3; W.arrive(w, w.bodies[0])
        self.assertEqual(W.holder(), w.tag); self.assertIn("master-key", w.queue); self.assertTrue(W.has_master(w))
        w.keys = {1}; self.assertFalse(W.has_master(w))                                    # D43: another key exists, the master stops working


class TestMasterKeyOffered(unittest.TestCase):
    def test_asker_simply_takes_it(self):                                                # D42, D44
        W = world(); a, b = W.W[0], W.W[1]
        for w in W.W:
            w.queue.clear()
        b.queue.append("master-key"); W.exchange(a, b, 0)
        self.assertIn("master-key", a.queue); self.assertNotIn("master-key", [r["item"] for r in W.refuse]); self.assertEqual(W.holder(), a.tag)


class TestRingConsume(unittest.TestCase):
    def test_ring_locks_even_if_unlocked(self):                                          # D51
        W = world(); W.unlocked.add(2); W.town.apply("ring", 2); self.assertNotIn(2, W.unlocked)

    def test_consume_swaps_with_most_opposite_and_ring_blocks(self):                     # D52, D54, D57
        W = world(); W.card_of = {0: "art_1:char0", 1: "art_1:char1", 2: "art_1:char2", 3: "art_1:char3"}; W.real = [0, 1, 2, 3]
        W.items["p0"] = {"id": "p0", "text": "( a )", "art": "art_1:char0", "kind": "object", "ckind": "bracket()"}
        W.items["p1"] = {"id": "p1", "text": "->", "art": "art_1:char1", "kind": "object", "ckind": "endpoint"}
        W.items["p2"] = {"id": "p2", "text": "word", "art": "art_1:char2", "kind": "object", "ckind": "endpoint"}
        for k in [k for k, v in W.items.items() if v["kind"] == "object" and k not in ("p0", "p1", "p2")]:
            W.items[k]["art"] = None
        import os
        from pathlib import Path
        from unittest.mock import patch
        participation = str(Path(__file__).resolve().parents[2] / "projects" / "collider" / "government" / "build10")
        W.rels = {}
        with patch.dict(os.environ, {"PAWNE_PARTICIPATION": participation}):
            W.town.apply("consume", 0)                                                   # here 1 (path) and 2 (object) are equally opposite to 0 (inside)
        inv = [e for e in W.events if e["event"] == "invitation"]; self.assertEqual(sorted(inv[0]["tied"]), ["Duck Pond", "Reza Pond"])
        sw = [e for e in W.events if e["event"] == "swapped"]; self.assertEqual(sw[0]["a"], "City Hall"); self.assertIn(sw[0]["b"], ("Duck Pond", "Reza Pond"))
        self.assertNotEqual(W.town.spot[0], 0)
        W2 = world(); W2.town.ring[1] = 1; W2.consume(1); self.assertTrue(any(e["event"] == "swap blocked by ring" for e in W2.events))

    def test_ties_go_to_invitations(self):                                                # D57, D58
        import os
        from pathlib import Path
        from unittest.mock import patch
        participation = str(Path(__file__).resolve().parents[2] / "projects" / "collider" / "government" / "build10")
        W = world(); W.real = [0, 1, 2, 3]; W.card_of = {}
        with patch.dict(os.environ, {"PAWNE_PARTICIPATION": participation}):
            W.consume(0)
        inv = [e for e in W.events if e["event"] == "invitation"]
        self.assertEqual(len(inv), 1); self.assertTrue(all(a["outcome"] in ("accept", "defer") for a in inv[0]["answers"]))
        self.assertIsNotNone(inv[0]["partner"])


def test_machines_read_art_and_pieces_combine_into_one_machine():
    """D60-D62, C32, C33: a reading joins the pieces it reaches into one art machine; combining carries through"""
    from pawne_engine.queues.world import World
    W = World.__new__(World)
    W.readings = {}; W.t = 0.0; W.log = lambda *a, **k: None
    W.items = {u: {"kind": "art"} for u in ("p:char1", "p:part4", "p:char2", "p:char3")}
    W.parent_of = {"p:part4": "p:char1", "p:char1": None, "p:char2": None, "p:char3": None}
    W.rels = {"p:char1": [{"a": "p:char1", "b": "p:char2", "kind": "touch"}], "p:char2": [{"a": "p:char2", "b": "p:char3", "kind": "above"}]}
    w = type("Wk", (), {"tag": "#ONE"})()
    assert W.understood_as("p:char1") == {"p:char1"}
    W.read_art(w, "p:char1", "object", "object")
    assert W.understood_as("p:char1") == {"p:char1"}
    W.read_art(w, "p:char1", "path", "path")
    assert W.art_in("p:char2", {"p:char1"}) and W.understood_as("p:char1") == {"p:char1", "p:char2"}
    W.read_art(w, "p:char2", "object", "path")
    W.read_art(w, "p:part4", "object", "inside")
    assert W.understood_as("p:char3") == {"p:char1", "p:char2", "p:char3", "p:part4"}
