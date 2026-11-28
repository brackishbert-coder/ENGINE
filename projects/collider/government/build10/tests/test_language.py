import unittest
import numpy as np
from stage7.language import Language
class LanguageTest(unittest.TestCase):
    def test_seed(self):
        a,b=Language(7),Language(7)
        for i in range(8):
            for l in (a,b): l.advance({'learned':True},i,{'a':['b']})
        self.assertEqual(a.history,b.history)
        self.assertEqual(len(a.ops),3)
        np.testing.assert_allclose(a.map([[100,100],[300,200]],.5,.8),b.map([[100,100],[300,200]],.5,.8))
    def test_mutation(self):
        a=Language(7); p=[[100,100],[300,200]]; a.advance({'learned':False},0,{}); q=a.map(p,1,.8); a.advance({'learned':True},1,{}); self.assertFalse(np.allclose(q,a.map(p,1,.8)))
