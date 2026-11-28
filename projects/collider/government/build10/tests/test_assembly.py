import unittest
from pathlib import Path
from assembly import PawnEAssembly
from assembly.audit import audit
from registry.book import Entry
from heuristics.wrapper import from_axiom_ledger
from open_interfaces.contracts import Source,InterpretationRequest,Proposal
ROOT=Path(__file__).resolve().parents[1]
class TestAssembly(unittest.TestCase):
 def test_18_axioms_18_heuristics(self):
  x=PawnEAssembly();self.assertEqual((len(x.axioms.entries()),len(x.heuristics.view())),(18,18))
 def test_non_enforcing_detach(self):
  x=PawnEAssembly();original=x.host;self.assertIs(x.detach_weather(),original);self.assertIsNone(x.weather)
 def test_no_autoswap(self):
  x=PawnEAssembly();x.host.encounter(conversation_index=0,time=4,pair=(0,3),location='City Square',midpoint=(1100,1600));self.assertEqual(x.host.snapshot(5)['slots'],x.host.space.initial_slots);self.assertEqual(x.host.additions,[]);self.assertEqual(len(x.host.space.pending),1)
 def test_heuristics_do_not_edit_axioms(self):
  x=PawnEAssembly();before=x.axioms.ledger();x.heuristics.add(x.heuristics.view()[0]);self.assertEqual(x.axioms.ledger(),before)
 def test_open_external_interpreter(self):
  x=PawnEAssembly()
  class Someone:
   id='someone'
   def interpret(self,request):return [Proposal(id='idea',interpreter_id=self.id,source_ids=(request.source.id,),kind='unresolved',at=None,payload={'a':'b'})]
  x.proposals.register(Someone());src=Source(id='s',kind='audio',sha256='a',uri='private',owner='somebody');res=x.proposals.submit('someone',InterpretationRequest(src));self.assertEqual(len(res),1);self.assertEqual(len(x.host.space.events),0)
 def test_integrity(self):self.assertTrue(audit()['source_integrity_ok'])
 def test_original_machine_source_present(self):
  self.assertTrue((ROOT/'original_machines/the_object_machine/sheet.py').is_file());self.assertTrue((ROOT/'original_machines/the_path_machine/sheet.py').is_file())
 def test_three_original_art(self):self.assertEqual(len(list((ROOT/'assets/original_art').glob('*'))),3)
if __name__=='__main__':unittest.main()
