import unittest,numpy as np
from stage3.onion import Onion,OnionHost
class TestOnion(unittest.TestCase):
 def test_roundtrip(self):
  p=[[1,2],[3,4]]; e=Onion([3,7,32]).translate(p,{'id':1}); np.testing.assert_allclose(Onion.recover(e),p,atol=1e-12)
  self.assertEqual(len(e['layers'][-1]['points'][0]),32)
 def test_distance(self):
  p=[[1,2],[3,4]]; e=Onion([4,11]).translate(p,{}); q=np.array(e['layers'][-1]['points']); self.assertAlmostEqual(np.linalg.norm(q[0]-q[1]),np.sqrt(8))
 def test_unresolved(self):
  h=OnionHost([3,8]); r=h.encounter(conversation_index=0,time=1,pair=(0,1),location='test',midpoint=(1,2)); self.assertEqual(r['decision'],'unresolved'); self.assertEqual(len(h.export()['onion']),1); self.assertEqual(len(h.space.events),0)
 def test_invalid(self):
  with self.assertRaises(ValueError): Onion([4,3])
