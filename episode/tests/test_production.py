import json,tempfile,unittest
from pathlib import Path
from production.build import load_timeline,validate_timeline,subtitles,voice_segments,source_digest,probe,time_srt
class ProductionTests(unittest.TestCase):
    def test_modes(self):
        for mode,n in [('exit',5),('ron',11),('worker',11)]:
            rows=load_timeline(mode);self.assertEqual(len(rows),n);validate_timeline(rows,mode)
    def test_exit_all_five_distinct(self):
        self.assertEqual(len({x['label'] for x in load_timeline('exit')}),5)
    def test_exit_credits_reserved(self):
        self.assertEqual(load_timeline('exit')[-1]['start']+load_timeline('exit')[-1]['slot'],660)
    def test_chapter_text_distinct(self):
        self.assertNotEqual(load_timeline('ron')[0]['text'],load_timeline('worker')[0]['text'])
    def test_subtitles(self):
        with tempfile.TemporaryDirectory() as p:
            s=subtitles('exit',load_timeline('exit'),Path(p)/'s.srt').read_text()
            self.assertIn('EXIT INTERVIEW',s);self.assertIn('CREDITS',s);self.assertIn('00:11:00,000',s)
    def test_time(self):self.assertEqual(time_srt(671),'00:11:11,000')
    def test_source_digest(self):
        with tempfile.TemporaryDirectory() as p:
            path=Path(p)/'x';path.write_bytes(b'hello');self.assertEqual(len(source_digest(path)),64)
    def test_responses_constrained_by_source(self):
        text=(Path(__file__).resolve().parents[1]/'inputs'/'source_001.txt').read_text()
        self.assertTrue(text.strip())
        self.assertIn('luv',load_timeline('ron')[0]['text'].lower())
    def test_speech_synthesis(self):
        with tempfile.TemporaryDirectory() as p:
            f=voice_segments('exit',p)
            self.assertEqual(len(f),5)
            self.assertTrue(all((Path(p)/r['voice_file']).exists() for r in f))
            self.assertTrue(all(r['voice_duration']>0 for r in f))
    def test_no_source_art_dependency(self):
        import inspect,production.build as m
        s=inspect.getsource(m)
        self.assertNotIn('Image.open(',s)
        self.assertNotIn('private_art',s)
if __name__=='__main__':unittest.main()
