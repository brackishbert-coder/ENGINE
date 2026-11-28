import unittest,tempfile,json
from pathlib import Path
from integration.host import LivePawnE,replay_original_lines
from integration.patch import patch
ROOT=Path(__file__).resolve().parents[1]
class TestLive(unittest.TestCase):
 def test_missing_choice_keeps_offer(self):
  h=LivePawnE();h.encounter(conversation_index=0,time=42,pair=(0,1),location='City Square',midpoint=(1230,1850))
  self.assertEqual(len(h.space.pending),1);self.assertEqual(h.additions,[])
 def test_real_character_names(self):
  h=LivePawnE();r=h.encounter(conversation_index=0,time=5,pair=(2,4),location='Library',midpoint=(900,1800))
  self.assertEqual(r['character_tags'],['#ONE','#TRASH'])
 def test_explicit_swap_and_time(self):
  h=LivePawnE(choices={'0':{'occupant':'someone','outcome':'redirect','target':'object','town_addition':{'id':'x','kind':'ring','duration':12}}})
  h.encounter(conversation_index=0,time=45,pair=(0,1),location='City Square',midpoint=(1230,1850))
  self.assertEqual(h.snapshot(44)['world_additions'],[])
  self.assertEqual(len(h.snapshot(50)['world_additions']),1)
  self.assertEqual(h.snapshot(58)['world_additions'],[])
  self.assertEqual(h.snapshot(50)['slots'][2],'object')
 def test_detach(self):
  h=LivePawnE();h.space.detach();self.assertEqual(h.space.slots,h.space.initial_slots)
 def test_no_addition_on_decline(self):
  h=LivePawnE(choices={'0':{'occupant':'person','outcome':'decline','town_addition':{'id':'x','kind':'ring','duration':10}}})
  with self.assertRaises(ValueError):h.encounter(conversation_index=0,time=5,pair=(0,1),location='x',midpoint=(2,2))
 def test_original_line_replay(self):
  h=replay_original_lines(ROOT/'upstream/film/ep2/lines.json')
  self.assertGreater(len(h.meetings),10);self.assertEqual(len(h.meetings),len(h.space.pending))
  self.assertTrue(h.space.verify_ledger(h.space.ledger()))
  self.assertTrue(all(x['midpoint'] is None for x in h.meetings))
 def test_replay_does_not_fake_geometry(self):
  with self.assertRaises(ValueError):replay_original_lines(ROOT/'upstream/film/ep2/lines.json', choices={'0':{'occupant':'a','outcome':'accept','town_addition':{'id':'x'}}})
 def test_patch_original_unchanged(self):
  p=ROOT/'upstream/film/ep2/sim2.py';s=p.read_bytes()
  with tempfile.TemporaryDirectory() as d:
   out=patch(p,Path(d)/'sim2.py');self.assertIn('_pawne_host.encounter',out.read_text())
  self.assertEqual(p.read_bytes(),s)
 def test_sources_independent(self):
  h=LivePawnE();self.assertEqual(len(h.registry.entries()),18);self.assertEqual(h.remainder.entries(),())
 def test_extension_runtime(self):
  h=LivePawnE();h.remainder.leave(entry_id='seed',author='a',kind='unassigned',content={'idea':'open'})
  h.workspace.copy(entry_id='seed',copy_id='copy',participant='b')
  h.workspace.remix(from_copy_id='copy',new_copy_id='v2',participant='b',content={'idea':'expanded'})
  h.workspace.submit(copy_id='v2',submission_id='submission',participant='b',claim='changed',declared_conditions={'test':'manual'})
  self.assertEqual(h.remainder.entries()[0]['content'],{'idea':'open'})
 def test_duplicate_conversation(self):
  h=LivePawnE();h.encounter(conversation_index=1,time=2,pair=(0,1),location='x',midpoint=(1,2))
  with self.assertRaises(ValueError):h.encounter(conversation_index=1,time=2,pair=(0,1),location='x',midpoint=(1,2))
if __name__=='__main__': unittest.main()
