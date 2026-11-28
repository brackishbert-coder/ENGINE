import unittest, tempfile
from pathlib import Path
from learning.host import LearningWitnessHost
from learning.patch import patch_learning

ROOT=Path(__file__).resolve().parents[1]
class LearningIntegrationTests(unittest.TestCase):
    def test_true_learning(self):
        h=LearningWitnessHost(); r=h.record_rule_exchange(conversation_index=0,when=1,teller=0,listener=1,rule='foo',before=['bar'],after=['bar','foo'],reported_learned=True,told_text='foo')
        self.assertEqual(r['learned_delta'],['foo']); self.assertEqual(len(h.export()['grammar_learning']['events']),1)
    def test_failed_learning(self):
        h=LearningWitnessHost();r=h.record_rule_exchange(conversation_index=0,when=2,teller=0,listener=1,rule='foo',before=['bar'],after=['bar'],reported_learned=False,told_text='foo')
        self.assertEqual(r['learned_delta'],[])
    def test_reject_false_claim(self):
        with self.assertRaises(ValueError):LearningWitnessHost().record_rule_exchange(conversation_index=0,when=2,teller=0,listener=1,rule='foo',before=[],after=[],reported_learned=True,told_text='foo')
    def test_reject_knowledge_loss(self):
        with self.assertRaises(ValueError):LearningWitnessHost().record_rule_exchange(conversation_index=0,when=2,teller=0,listener=1,rule='foo',before=['bar'],after=[],reported_learned=False,told_text='foo')
    def test_source_intact_and_hook_placed(self):
        src=ROOT/'upstream/film/ep2/sim2.py'
        import hashlib
        before=hashlib.sha256(src.read_bytes()).digest()
        with tempfile.TemporaryDirectory() as d:
            target=patch_learning(src,Path(d)/'sim2.py'); content=target.read_text()
            self.assertIn('record_rule_exchange(',content)
            self.assertIn('make_convo',content)
            self.assertEqual(hashlib.sha256(src.read_bytes()).digest(),before)
    def test_unresolved_offers(self):
        h=LearningWitnessHost(); h.encounter(conversation_index=0,time=3,pair=(0,1),location='Square',midpoint=(3.,4.))
        self.assertEqual(len(h.export()['participation']['unresolved']),1)
        self.assertEqual(h.export()['world_additions'],[])
if __name__=='__main__':unittest.main()
