import unittest
from types import SimpleNamespace
from stage4.agency import AgencyHost
class TestAgency(unittest.TestCase):
 def test_seek(self):
  h=AgencyHost([3,17]); a=[SimpleNamespace(i=i,x=0,y=0) for i in range(3)]; k=[{'a'},{'a'},{'b','c'}]; self.assertEqual(h.seek(a[0],a,k,0).i,2); self.assertEqual(k,[{'a'},{'a'},{'b','c'}]); self.assertEqual(len(h.space.events),0)
 def test_extra_coordinates(self):
  h=AgencyHost([3,17]); a=[SimpleNamespace(i=i,x=0,y=0) for i in range(2)]; h.seek(a[0],a,[{'a'},{'b'}],0); e=h.agency[0]; self.assertGreater(e['candidates'][0]['distance'],0); self.assertEqual(len(e['coordinates'][0]),17)
