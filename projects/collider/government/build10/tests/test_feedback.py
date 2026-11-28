import unittest
from stage5.feedback import FeedbackHost
class TestFeedback(unittest.TestCase):
 def test_delivery(self):
  h=FeedbackHost([3,17]); k=[{'a'},{'b'}]; self.assertTrue(h.transmit(0,1,'a',k,{'a','b'},0)); h.outcome(True); self.assertEqual(k,[{'a'},{'b'}]); self.assertTrue(h.feedback[0]['learned'])
 def test_obstruction(self):
  h=FeedbackHost([3,17],obstruct=True); self.assertFalse(h.transmit(0,1,'a',[{'a'},{'b'}],{'a','b'},0))
 def test_ownership(self):
  h=FeedbackHost([3,17]); self.assertRaises(ValueError,h.transmit,0,1,'b',[{'a'},{'b'}],{'a','b'},0)
