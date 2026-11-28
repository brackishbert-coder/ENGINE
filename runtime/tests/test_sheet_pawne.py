import json,unittest,tempfile
from pathlib import Path
from PIL import Image
from engine.image_readers import observe,starter_readers
from engine.director_adapter import plan_observation
from sheet_integration.host import SheetLivePawnE
from sheet_integration.patch import patch_sheet
from sheet_integration.visualize import overlay_plan
ROOT=Path(__file__).resolve().parents[1]
class TestSheetLive(unittest.TestCase):
    def setUp(self):
        self.images={'synthetic':Image.new('RGB',(40,40),'white')}
        self.o=observe(self.images,starter_readers())
        self.reader=next(iter(self.o))
        self.selection={'0':{'reader_id':self.reader,'state_id':'synthetic','interpretation_id':'tester'}}
    def test_no_default_choice(self):
        h=SheetLivePawnE(observations=self.o,selections=self.selection)
        h.encounter(conversation_index=0,time=6,pair=(0,1),location='City Square',midpoint=(1200,1800))
        e=h.export()
        self.assertEqual(len(e['sheet_engine']['plans']),1)
        self.assertEqual(e['sheet_engine']['plans'][0]['status'],'proposed_not_executed')
        self.assertEqual(len(e['participation']['unresolved']),1)
        self.assertEqual(e['world_additions'],[])
    def test_no_selection_no_plan(self):
        h=SheetLivePawnE(observations=self.o)
        h.encounter(conversation_index=0,time=6,pair=(0,1),location='City Square',midpoint=(1200,1800))
        self.assertFalse(h.sheet_plans)
    def test_invalid_reader_doesnt_get_guessed(self):
        h=SheetLivePawnE(observations=self.o,selections={'0':{'reader_id':'invalid','state_id':'synthetic','interpretation_id':'tester'}})
        with self.assertRaises(KeyError):h.encounter(conversation_index=0,time=6,pair=(0,1),location='City Square',midpoint=(1200,1800))
    def test_detach_stops_new_plans(self):
        h=SheetLivePawnE(observations=self.o,selections=self.selection)
        h.detach_sheet()
        h.encounter(conversation_index=0,time=6,pair=(0,1),location='City Square',midpoint=(1200,1800))
        self.assertEqual(len(h.sheet_plans),0)
    def test_patch_copies_simulator(self):
        original=ROOT/'upstream/film/ep2/sim2.py';before=original.read_bytes()
        with tempfile.TemporaryDirectory() as t:
            dest=Path(t)/'sim2.py';patch_sheet(original,dest)
            self.assertIn('sheet_integration.host',dest.read_text())
            self.assertEqual(original.read_bytes(),before)
    def test_private_pixels_do_not_enter_plan(self):
        h=SheetLivePawnE(observations=self.o,selections=self.selection)
        h.encounter(conversation_index=0,time=6,pair=(0,1),location='City Square',midpoint=(1200,1800))
        p=h.sheet_plans[0]['plan']
        self.assertFalse(any('source_image' in k or 'source_path' in k for k in p))
        self.assertFalse(any(k in json.dumps(p) for k in ('image_bytes','image_path','base64')))
    def test_review_render_does_not_mutate_original(self):
        plan=plan_observation(self.reader,'synthetic',self.o[self.reader]['synthetic'],interpretation_id='tester')
        with tempfile.TemporaryDirectory() as t:
            base=Path(t)/'base.png';out=Path(t)/'out.png'
            Image.new('RGB',(2400,3000),'white').save(base)
            b=base.read_bytes();overlay_plan(base,plan,out)
            self.assertEqual(b,base.read_bytes());self.assertNotEqual(b,out.read_bytes())
if __name__=='__main__':unittest.main()
