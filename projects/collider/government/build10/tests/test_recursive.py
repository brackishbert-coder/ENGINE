import unittest
import numpy as np
from stage9.recursive import Graph,RecursiveHost,digest
class RecursiveTests(unittest.TestCase):
    def test_depth_and_recovery(self):
        g=Graph(); k=g.add([[1,2],[3,4]])
        for _ in range(40):
            parent=k; k=g.interpret(k) if _<3 else g.add(np.pad(np.array(g.nodes[k]['points']),((0,0),(0,1))),k,{'operator':'test padding'})
            if _<3: np.testing.assert_allclose(g.recover(k),g.nodes[parent]['points'])
        self.assertEqual(g.nodes[k]['dimension'],42)
        self.assertTrue(all(digest(v)==k for k,v in g.nodes.items()))
    def test_ambiguity(self):
        g=Graph(); k=g.add([[1,2],[1,2]]); o=g.offer(g.interpret(k),0)
        self.assertIsNone(o['candidate_index']); self.assertEqual(o['status'],'unresolved')
    def test_gate(self):
        for blocked in (False,True):
            h=RecursiveHost((3,5,17),obstruct=blocked)
            self.assertEqual(h.transmit(0,1,'a',[{'a'},{'b'}],{'a','b'},1),not blocked)
            self.assertEqual(h.graph.offers[0]['status'],'unresolved')
