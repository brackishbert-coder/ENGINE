import unittest,json,tempfile,sys,copy
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from bridge.live_to_episode import load_events,witnessed_cues,timeline,create_review
EVENTS=ROOT/'runtime/review/learning_live/live_events.json'
FILM=ROOT/'episode/assets/base_episode_24m48s.mp4'
class TestBridge(unittest.TestCase):
 def test_original_events_load(self):
  d,e,m=load_events(EVENTS);self.assertGreater(len(e),0);self.assertGreater(len(m),0)
 def test_learning_witness_validity(self):
  d,e,m=load_events(EVENTS)
  self.assertEqual(sum(x['reported_learned'] for x in e),8)
 def test_no_fake_character_speech(self):
  d,e,m=load_events(EVENTS)
  for c in witnessed_cues(d,e,m):self.assertEqual(c['source_kind'],'witness-based newly authored commentary')
 def test_unresolved_kept(self):
  d,e,m=load_events(EVENTS)
  self.assertEqual(len(d['participation']['unresolved']),len(d['meetings']))
 def test_no_automatic_modifications(self):
  d,e,m=load_events(EVENTS);self.assertEqual(d['world_additions'],[])
 def test_different_events_change_narration(self):
  d,e,m=load_events(EVENTS)
  s=witnessed_cues(d,e,m)[0]['text'];e2=copy.deepcopy(e);e2[0]['rule']='different-rule'
  self.assertNotEqual(s,witnessed_cues(d,e2,m)[0]['text'])
 def test_timeline_monotonic(self):
  d,e,m=load_events(EVENTS);rows=timeline(witnessed_cues(d,e,m,max_cues=4),seconds=36)
  self.assertEqual([r['start'] for r in rows],[0,9,18,27])
 def test_manifest_no_art_and_provenance(self):
  with tempfile.TemporaryDirectory() as t:
   m=create_review(EVENTS,FILM,t,encode=False)
   self.assertEqual(m['input_source_art_images'],[])
   self.assertFalse(m['narration_is_original_character_dialogue'])
   self.assertEqual(m['unresolved_meetings'],4)
 def test_corrupt_learning_witness_rejected(self):
  d=json.loads(EVENTS.read_text());d['grammar_learning']['events'][0]['learned_delta']=[]
  with tempfile.TemporaryDirectory() as t:
   p=Path(t)/'bad.json';p.write_text(json.dumps(d))
   with self.assertRaises(AssertionError):load_events(p)
if __name__=='__main__':unittest.main()
